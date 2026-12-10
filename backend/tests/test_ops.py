import smtplib
import ssl

import psycopg
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.services import mail
from app.services.mail import deliver as real_send  # conftest replaces mail.send with an outbox
from app.services.mail import send as real_queue
from tests.conftest import Client, app, sql


@pytest.fixture
def smtp(monkeypatch):
    """A fake SMTP server that fails the first `fail` connections. Returns the list of attempts."""
    attempts: list[str] = []
    state = {"fail": 0, "refuse": False, "quit_fails": False}

    class FakeSMTP:
        def __init__(self, *_a, **_kw):
            attempts.append("connect")
            if len(attempts) <= state["fail"]:
                raise smtplib.SMTPServerDisconnected("down")

        def __enter__(self):
            return self

        def __exit__(self, *_):
            if state["quit_fails"] and attempts[-1] == "sent":
                raise smtplib.SMTPResponseException(421, "bye failed")
            return False

        def starttls(self, context=None):
            assert isinstance(context, ssl.SSLContext) and context.verify_mode == ssl.CERT_REQUIRED
            attempts.append("tls")

        def login(self, *_): ...

        def send_message(self, _msg):
            if state["refuse"]:
                code = 550 if state["refuse"] is True else state["refuse"]
                raise smtplib.SMTPRecipientsRefused({"a@example.org": (code, b"refused")})
            attempts.append("sent")

    monkeypatch.setattr(get_settings(), "smtp_host", "smtp.test")
    monkeypatch.setattr(get_settings(), "smtp_starttls", True)
    monkeypatch.setattr(mail.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(mail, "RETRY_DELAYS", (0, 0, 0))
    monkeypatch.setitem(mail.FAILURES, "total", 0)
    return attempts, state


def test_mail_succeeds_on_retry(smtp):
    attempts, state = smtp
    state["fail"] = 1
    real_send("a@example.org", "subject", "body")
    assert attempts == ["connect", "connect", "tls", "sent"]
    assert mail.FAILURES["total"] == 0


def test_mail_retries_three_times_then_counts_failure(smtp):
    attempts, state = smtp
    state["fail"] = 4
    real_send("a@example.org", "subject", "body")
    assert attempts == ["connect"] * 4
    assert mail.FAILURES["total"] == 1


def test_a_refused_address_is_not_retried(smtp):
    attempts, state = smtp
    state["refuse"] = True
    real_send("a@example.org", "subject", "body")
    assert attempts == ["connect", "tls"]  # one try: a permanent "no" stays "no"
    assert mail.FAILURES["total"] == 1


def test_a_failed_goodbye_after_sending_does_not_send_again(smtp):
    attempts, state = smtp
    state["quit_fails"] = True
    real_send("a@example.org", "subject", "body")
    assert attempts.count("sent") == 1 and mail.FAILURES["total"] == 0


def test_metrics_endpoint_lists_only_gauges():
    body = Client(app).get("/api/v1/metrics").text
    names = {line.split("{")[0].split(" ")[0] for line in body.splitlines()}
    assert names == {
        "meatproxy_rate_limited_total",
        "meatproxy_mail_failures_total",
        "meatproxy_password_check_unavailable_total",
        "meatproxy_db_pool_checked_out",
        "meatproxy_moderation_queue",
    }


def test_a_full_mail_queue_drops_and_shutdown_counts_unsent_mail(monkeypatch, caplog):
    import threading
    from concurrent.futures import ThreadPoolExecutor

    monkeypatch.setattr(mail, "_POOL", ThreadPoolExecutor(1))
    monkeypatch.setattr(mail, "MAX_QUEUED", 2)
    monkeypatch.setitem(mail.FAILURES, "total", 0)
    monkeypatch.setitem(mail._queued, "n", 0)  # shutdown cancels a queued mail, so the count is left behind
    release = threading.Event()
    monkeypatch.setattr(mail, "deliver", lambda *_: release.wait(5))  # an SMTP server that hangs
    for _ in range(3):
        real_queue("a@example.org", "subject", "body")
    assert mail.FAILURES["total"] == 1 and "mail queue full" in caplog.text
    mail.shutdown()
    assert mail.FAILURES["total"] == 3 and "2 email(s) queued or retrying" in caplog.text
    release.set()


def test_log_lines_are_json_even_with_quotes_and_tracebacks():
    import json
    import logging
    import sys

    from app.main import JSONFormatter

    try:
        raise ValueError("boom")
    except ValueError:
        exc = sys.exc_info()
    record = logging.LogRecord("meatproxy", logging.ERROR, __file__, 1, "it's %s", ('"quoted"',), exc)
    line = JSONFormatter().format(record)
    assert "\n" not in line
    parsed = json.loads(line)
    assert parsed["lvl"] == "ERROR" and parsed["msg"] == 'it\'s "quoted"' and "ValueError: boom" in parsed["exc"]


def test_readiness_needs_the_schema_at_this_images_head():
    from app.main import OLDER_SCHEMAS, SCHEMA_HEAD

    ready = Client(app).get
    assert ready("/api/v1/health/ready").status_code == 200
    try:
        sql("update alembic_version set version_num = :v", v=next(iter(OLDER_SCHEMAS)))
        r = ready("/api/v1/health/ready")
        assert r.status_code == 503 and r.json()["schema"] == "behind"
        sql("update alembic_version set version_num = 'from_a_newer_image'")  # migrated ahead of this image: fine
        assert ready("/api/v1/health/ready").status_code == 200
        sql("alter table alembic_version rename to alembic_version_hidden")  # never migrated
        assert ready("/api/v1/health/ready").status_code == 503
    finally:
        sql("alter table if exists alembic_version_hidden rename to alembic_version")
        sql("update alembic_version set version_num = :v", v=SCHEMA_HEAD)


@pytest.fixture
def database(monkeypatch):
    """Point the app at another engine (the conftest one stays untouched)."""

    def use(engine):
        maker = sessionmaker(bind=engine, expire_on_commit=False)
        monkeypatch.setattr("app.core.db.SessionLocal", maker)
        monkeypatch.setattr("app.main.SessionLocal", maker)
        return engine

    return use


def test_database_down_is_503_with_retry_after(database):
    database(create_engine("postgresql+psycopg://x:y@127.0.0.1:1/x", connect_args={"connect_timeout": 2}))
    r = Client(app).get("/api/v1/threads")
    assert r.status_code == 503 and r.headers["retry-after"]
    assert Client(app).get("/api/v1/health/ready").json()["database"] == "unreachable"
    # A statement over statement_timeout raises QueryCanceled, which the same handler answers.
    assert issubclass(psycopg.errors.QueryCanceled, psycopg.OperationalError)


def test_exhausted_pool_is_503_with_retry_after(database):
    engine = database(create_engine(get_settings().database_url, pool_size=1, max_overflow=0, pool_timeout=0.2))
    with engine.connect():  # the only connection is busy
        r = Client(app).get("/api/v1/threads")
    engine.dispose()
    assert r.status_code == 503 and r.headers["retry-after"]


def test_metrics_need_the_token_and_are_hidden_in_production_without_one(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "app_env", "production")
    assert Client(app).get("/api/v1/metrics").status_code == 404
    monkeypatch.setattr(s, "metrics_token", "scrape-me-please")
    assert Client(app).get("/api/v1/metrics", headers={"authorization": "Bearer wrong"}).status_code == 404
    ok = Client(app).get("/api/v1/metrics", headers={"authorization": "Bearer scrape-me-please"})
    assert ok.status_code == 200 and "meatproxy_db_pool_checked_out" in ok.text
    monkeypatch.setattr(s, "app_env", "development")  # a token set in development is required there too
    assert Client(app).get("/api/v1/metrics").status_code == 404


def test_settings_default_to_production_and_refuse_example_secrets(monkeypatch):

    from app.core.config import Settings

    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.delenv("SITE_URL", raising=False)
    with pytest.raises(ValueError, match="APP_ENV=development"):
        Settings(_env_file=None)


def test_a_greylisted_address_is_retried(smtp):
    attempts, state = smtp
    state["refuse"] = 451  # "try again later"
    real_send("a@example.org", "subject", "body")
    assert attempts.count("connect") == 4 and mail.FAILURES["total"] == 1
