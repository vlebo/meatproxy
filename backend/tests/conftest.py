import os
import re

os.environ.setdefault("APP_ENV", "development")
os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://meatproxy:meatproxy@127.0.0.1:55432/meatproxy_test")
os.environ["SMTP_HOST"] = ""
# The schema fixture drops everything in the target database: never let an exported dev/prod URL reach it.
if not os.environ["DATABASE_URL"].split("?")[0].endswith("_test"):
    raise SystemExit(f"Refusing to run tests: DATABASE_URL must name a *_test database ({os.environ['DATABASE_URL']}).")

import pytest  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from alembic import command  # noqa: E402
from app.cli import init  # noqa: E402
from app.core.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services import mail  # noqa: E402

OUTBOX: list[tuple[str, str, str]] = []


@pytest.fixture(scope="session", autouse=True)
def schema():
    with engine.begin() as c:
        c.execute(text("drop schema public cascade; create schema public"))
    command.upgrade(Config("alembic.ini"), "head")  # also exercises the migration
    yield


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    tables = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
    with engine.begin() as c:
        c.execute(text(f"truncate {tables} restart identity cascade"))
    init()
    OUTBOX.clear()
    monkeypatch.setattr(mail, "send", lambda to, subject, body: OUTBOX.append((to, subject, body)))
    # No network in tests: the breached-password service answers "not breached" (tests/test_security.py covers it).
    monkeypatch.setattr("app.api.v1.auth.password_breached", lambda password: False)
    yield


class Client(TestClient):
    """TestClient that performs the double-submit CSRF dance like the browser does."""

    def request(self, method, url, **kw):
        if method.upper() not in ("GET", "HEAD", "OPTIONS"):
            if "mp_csrf" not in self.cookies:
                super().request("GET", "/api/v1/auth/csrf")
            kw["headers"] = {"x-csrf-token": self.cookies.get("mp_csrf"), **(kw.get("headers") or {})}
        return super().request(method, url, **kw)


@pytest.fixture
def client():
    return Client(app)


def token_from_outbox(kind: str = "verify-email") -> str:
    for _to, _subject, body in reversed(OUTBOX):
        m = re.search(rf"/{kind}\?token=([\w-]+)", body)
        if m:
            return m.group(1)
    raise AssertionError("no token mailed")


def register(c: Client, username="KernelPanic", email=None, verify=True, password="correct horse battery") -> Client:
    r = c.post(
        "/api/v1/auth/register",
        json={
            "username": username,
            "email": email or f"{username.lower()}@example.org",
            "password": password,
            "accept_rules": True,
            "confirm_adult": True,
        },
    )
    assert r.status_code == 201, r.text
    if verify:
        assert c.post("/api/v1/auth/verify-email", json={"token": token_from_outbox()}).status_code == 200
    return c


def sql(statement: str, **params) -> None:
    """Change the test database directly (setup a test can't reach through the API)."""
    with SessionLocal.begin() as db:
        db.execute(text(statement), params)


def make_role(username: str, role: str) -> None:
    sql("update users set role=:r where username_lower=:u", r=role, u=username.lower())


def age_account(username: str, days: int = 3) -> None:
    sql(
        "update users set created_at = now() - make_interval(days => :d) where username_lower = :u",
        d=days,
        u=username.lower(),
    )


def moderator(name="testmod") -> Client:
    c = register(Client(app), name, f"{name}@example.org")
    make_role(name, "moderator")
    return c


def act(mod: Client, action: str, target_type: str, target_id: str, **extra):
    return mod.post(
        "/api/v1/admin/moderation/actions",
        json={"action": action, "target_type": target_type, "target_id": target_id, "reason": "test", **extra},
    )


def new_thread(c, title="DNS. It's always DNS.", body="It was **DNS**.", channel="production-is-down"):
    r = c.post("/api/v1/threads", json={"channel": channel, "title": title, "body": body})
    assert r.status_code == 201, r.text
    return r.json()


@pytest.fixture
def human(client):
    return register(client)


@pytest.fixture
def other():
    return register(Client(app), "nullbyte", "null@example.org")
