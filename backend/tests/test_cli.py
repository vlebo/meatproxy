import pytest
from sqlalchemy import text

from app import cli
from app.core.config import get_settings
from app.core.db import SessionLocal
from tests.conftest import Client, app


def answers(monkeypatch, username="root_op", email="op@example.org", password="operator password", repeat=None):
    lines = iter([username, email])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(lines))
    passwords = iter([password, password if repeat is None else repeat])
    monkeypatch.setattr(cli.getpass, "getpass", lambda _prompt: next(passwords))


def test_create_admin_makes_a_verified_admin_who_can_log_in(monkeypatch):
    answers(monkeypatch)
    cli.create_admin()
    c = Client(app)
    r = c.post("/api/v1/auth/login", json={"identifier": "root_op", "password": "operator password"})
    assert r.status_code == 200
    me = c.get("/api/v1/auth/me").json()
    assert me["role"] == "admin" and me["verified"]


@pytest.mark.parametrize(
    "bad",
    [
        {"username": "x"},  # too short
        {"username": "deleted_op"},  # system prefix
        {"email": "not-an-address"},
        {"password": "short"},
        {"repeat": "another password"},
    ],
)
def test_create_admin_refuses_bad_input(monkeypatch, bad):
    answers(monkeypatch, **bad)
    with pytest.raises(SystemExit):
        cli.create_admin()
    with SessionLocal() as db:
        assert db.scalar(text("select count(*) from users")) == 0


def test_create_admin_refuses_a_taken_name(monkeypatch):
    answers(monkeypatch)
    cli.create_admin()
    answers(monkeypatch, email="other@example.org")
    with pytest.raises(SystemExit, match="already exists"):
        cli.create_admin()


def test_seed_dev_refuses_production(monkeypatch):
    monkeypatch.setattr(get_settings(), "app_env", "production")
    with pytest.raises(SystemExit, match="production"):
        cli.seed_dev()
    with SessionLocal() as db:
        assert db.scalar(text("select count(*) from users")) == 0


def test_seed_dev_is_idempotent(capsys):
    cli.seed_dev()
    cli.seed_dev()
    assert "already present" in capsys.readouterr().out
    with SessionLocal() as db:
        assert db.scalar(text("select count(*) from users where username like 'demo_%'")) == 3
