from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text

from app.core.config import get_settings
from app.core.db import SessionLocal
from tests.conftest import OUTBOX, Client, app, register, sql, token_from_outbox


def test_register_login_logout_flow(client):
    register(client, verify=False)
    me = client.get("/api/v1/auth/me").json()
    assert me["authenticated"] and me["meat_id"] == "meat_000001" and not me["verified"]
    client.post("/api/v1/auth/verify-email", json={"token": token_from_outbox()})
    assert client.get("/api/v1/auth/me").json()["verified"]
    assert client.post("/api/v1/auth/logout").status_code == 200
    assert client.get("/api/v1/auth/me").json() == {"authenticated": False}
    r = client.post(
        "/api/v1/auth/login", json={"identifier": "kernelpanic@example.org", "password": "correct horse battery"}
    )
    assert r.status_code == 200
    cookie = r.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie


def test_verification_token_single_use(client):
    register(client, verify=False)
    tok = token_from_outbox()
    assert client.post("/api/v1/auth/verify-email", json={"token": tok}).status_code == 200
    # Used: it no longer does anything, it only tells a second click (another device) that it already worked.
    again = client.post("/api/v1/auth/verify-email", json={"token": tok})
    assert again.status_code == 200 and "Already verified" in again.json()["message"]


def test_wrong_password_and_unknown_user_look_identical(client):
    register(client)
    a = client.post("/api/v1/auth/login", json={"identifier": "kernelpanic", "password": "wrong-password"})
    b = client.post("/api/v1/auth/login", json={"identifier": "nobody", "password": "wrong-password"})
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


def test_duplicate_email_does_not_enumerate(client):
    register(client)
    r = Client(app).post(
        "/api/v1/auth/register",
        json={
            "username": "another",
            "email": "KERNELPANIC@example.org",
            "password": "correct horse battery",
            "accept_rules": True,
            "confirm_adult": True,
        },
    )
    assert r.status_code == 201 and r.json()["message"].startswith("If that address")
    assert "already has one" in OUTBOX[-1][2]


def test_username_rules(client):
    def reg(name):
        return Client(app).post(
            "/api/v1/auth/register",
            json={
                "username": name,
                "email": f"{abs(hash(name))}@example.org",
                "password": "correct horse battery",
                "accept_rules": True,
                "confirm_adult": True,
            },
        )

    assert reg("admin").status_code == 422
    assert reg("bad name!").status_code == 422
    assert reg("Meat_Lover").status_code == 422
    assert reg("Unique").status_code == 201
    assert reg("UNIQUE").status_code == 409  # case-insensitive uniqueness


def test_must_accept_rules_and_be_adult(client):
    r = client.post(
        "/api/v1/auth/register",
        json={
            "username": "kid",
            "email": "k@example.org",
            "password": "correct horse battery",
            "accept_rules": True,
            "confirm_adult": False,
        },
    )
    assert r.status_code == 422


def test_csrf_required():
    raw = Client(app)
    from fastapi.testclient import TestClient

    plain = TestClient(app)
    assert plain.post("/api/v1/auth/login", json={"identifier": "x", "password": "y"}).status_code == 403
    plain.get("/api/v1/auth/csrf")
    forged = plain.post(
        "/api/v1/auth/login", json={"identifier": "x", "password": "y"}, headers={"x-csrf-token": "abc.def"}
    )
    assert forged.status_code == 403
    assert raw.post("/api/v1/auth/login", json={"identifier": "x", "password": "y"}).status_code == 401


def test_password_reset_revokes_sessions(client):
    register(client)
    other_browser = Client(app)
    other_browser.post("/api/v1/auth/login", json={"identifier": "kernelpanic", "password": "correct horse battery"})
    assert client.post("/api/v1/auth/forgot-password", json={"email": "kernelpanic@example.org"}).status_code == 202
    assert client.post("/api/v1/auth/forgot-password", json={"email": "ghost@example.org"}).status_code == 202
    tok = token_from_outbox("reset-password")
    assert (
        client.post("/api/v1/auth/reset-password", json={"token": tok, "password": "a whole new password"}).status_code
        == 200
    )
    assert not other_browser.get("/api/v1/auth/me").json()["authenticated"]
    assert (
        client.post("/api/v1/auth/reset-password", json={"token": tok, "password": "again again again"}).status_code
        == 400
    )
    assert (
        client.post(
            "/api/v1/auth/login", json={"identifier": "kernelpanic", "password": "a whole new password"}
        ).status_code
        == 200
    )


def test_session_expiry_and_revocation(client):
    register(client)
    sessions = client.get("/api/v1/me/sessions").json()
    assert len(sessions) == 1 and sessions[0]["current"]
    sql("update sessions set expires_at=:t", t=datetime.now(UTC) - timedelta(seconds=1))
    assert not client.get("/api/v1/auth/me").json()["authenticated"]


def test_active_session_slides_past_30_days(client):
    register(client)

    def age_session(days):  # "move the clock forward": shift the session's timestamps into the past
        with SessionLocal() as db:
            db.execute(
                text(
                    "update sessions set expires_at = expires_at - make_interval(days => :d),"
                    " last_used_at = last_used_at - make_interval(days => :d)"
                ),
                {"d": days},
            )
            db.commit()

    def expires_at():
        with SessionLocal() as db:
            return db.scalar(text("select expires_at from sessions"))

    def request_slides_session():
        before = expires_at()
        r = client.get("/api/v1/auth/me")
        assert r.json()["authenticated"]
        assert expires_at() > before + timedelta(days=1)
        cookie = next(c for c in r.headers.get_list("set-cookie") if c.startswith("mp_session="))
        assert f"Max-Age={get_settings().session_days * 86400}" in cookie and "HttpOnly" in cookie

    age_session(29)
    request_slides_session()
    age_session(2)  # 31 days after login
    request_slides_session()


def test_a_session_ends_at_the_absolute_cap_however_much_it_is_used(client):
    register(client)
    cap = get_settings().session_max_days
    # Logged in cap-1 days ago and in use ever since: still valid, but renewal stops at the cap.
    sql("update sessions set created_at = now() - make_interval(days => :d), last_used_at = null", d=cap - 1)
    assert client.get("/api/v1/auth/me").json()["authenticated"]
    with SessionLocal() as db:
        left = db.scalar(text("select expires_at - now() from sessions"))
    assert timedelta(hours=23) < left <= timedelta(days=1)
    sql(
        "update sessions set created_at = now() - make_interval(days => :d), expires_at = now() + interval '1 day'",
        d=cap,
    )
    assert not client.get("/api/v1/auth/me").json()["authenticated"]


def test_a_burned_account_login_cap_spares_sessions_and_clears_on_reset(client):
    from app.core.security import ip_hash

    register(client)
    sql(
        "insert into rate_limit_hits (key, at) select :k, now() from generate_series(1, 200)",
        k=ip_hash("login-acct:kernelpanic"),
    )
    login = {"identifier": "kernelpanic", "password": "correct horse battery"}
    assert Client(app).post("/api/v1/auth/login", json=login).status_code == 429
    assert client.get("/api/v1/auth/me").json()["authenticated"]  # signed-in browsers are not locked out
    client.post("/api/v1/auth/forgot-password", json={"email": "kernelpanic@example.org"})
    new = "a whole new password"
    assert client.post(
        "/api/v1/auth/reset-password", json={"token": token_from_outbox("reset-password"), "password": new}
    ).is_success
    assert Client(app).post("/api/v1/auth/login", json={**login, "password": new}).status_code == 200


def test_session_rotation_on_login(client):
    register(client)
    before = client.cookies.get("mp_session")
    client.post("/api/v1/auth/login", json={"identifier": "kernelpanic", "password": "correct horse battery"})
    assert client.cookies.get("mp_session") != before
    with SessionLocal() as db:
        assert db.execute(text("select count(*) from sessions")).scalar() == 1


def test_login_rate_limited(client):
    register(client)
    codes = [
        client.post("/api/v1/auth/login", json={"identifier": "kernelpanic", "password": "nope-nope"}).status_code
        for _ in range(12)
    ]
    assert 429 in codes


def test_tokens_stored_hashed(client):
    register(client)
    raw = client.cookies.get("mp_session")
    with SessionLocal() as db:
        hashes = db.execute(text("select token_hash from sessions")).scalars().all()
    assert raw not in hashes


def test_ratelimit_keys_stored_hashed(client):
    # The privacy page promises no raw IPs or emails in rate-limit storage.
    register(client)
    client.post("/api/v1/auth/login", json={"identifier": "kernelpanic@example.org", "password": "nope-nope"})
    with SessionLocal() as db:
        keys = db.execute(text("select key from rate_limit_hits")).scalars().all()
    assert keys
    assert not [k for k in keys if "@" in k or "kernelpanic" in k or "testclient" in k or ":" in k]


def test_login_limit_does_not_lock_out_the_owner(client):
    register(client)
    attacker = Client(app, client=("203.0.113.9", 1234))
    for _ in range(12):
        attacker.post("/api/v1/auth/login", json={"identifier": "kernelpanic", "password": "nope-nope"})
    owner = Client(app, client=("198.51.100.7", 1234))
    r = owner.post("/api/v1/auth/login", json={"identifier": "kernelpanic", "password": "correct horse battery"})
    assert r.status_code == 200


def test_login_account_limit_across_ips(client):
    register(client)
    register(Client(app, client=("192.0.2.1", 1234)), username="OtherMeat")
    bad = {"identifier": "kernelpanic", "password": "nope-nope"}
    for i in range(200):  # 20 IPs x 10 tries: each stays under the per-IP limits
        r = Client(app, client=(f"203.0.113.{i // 10}", 1234)).post("/api/v1/auth/login", json=bad)
        assert r.status_code == 401, (i, r.text)
    fresh = Client(app, client=("198.51.100.7", 1234))
    assert fresh.post("/api/v1/auth/login", json=bad).status_code == 429
    good = {"identifier": "othermeat", "password": "correct horse battery"}
    assert fresh.post("/api/v1/auth/login", json=good).status_code == 200


def test_prune_removes_dead_sessions_and_tokens(client):
    from app.cli import prune

    register(client)  # one live session, one used verify token
    sql("update sessions set expires_at = now() - interval '1 day'")
    prune()
    with SessionLocal() as db:
        assert db.execute(text("select count(*) from sessions")).scalar() == 0
        assert db.execute(text("select count(*) from auth_tokens")).scalar() == 1  # used, but not yet expired
        db.execute(text("update auth_tokens set expires_at = now() - interval '1 second'"))
        db.commit()
    prune()
    with SessionLocal() as db:
        assert db.execute(text("select count(*) from auth_tokens")).scalar() == 0


def test_ratelimit_is_shared_and_pruned():
    """Limits live in Postgres: two separate sessions (think: two worker processes) share one budget."""
    from datetime import UTC, datetime, timedelta

    from fastapi import HTTPException

    from app.core import ratelimit

    with SessionLocal() as a, SessionLocal() as b:
        ratelimit.check(a, "probe:shared", 2, 60)
        ratelimit.check(b, "probe:shared", 2, 60)
        try:
            ratelimit.check(a, "probe:shared", 2, 60)
            raise AssertionError("third hit should be limited")
        except HTTPException as e:
            assert e.status_code == 429
        a.execute(text("update rate_limit_hits set at = :t"), {"t": datetime.now(UTC) - timedelta(days=2)})
        a.commit()
        assert ratelimit.prune(a) == 2
        a.commit()
        ratelimit.check(a, "probe:shared", 2, 60)  # budget is back


def test_stale_csrf_cookie_recovers():
    """After CSRF_SECRET rotation the old cookie is invalid: the client must get a fresh one, not be stuck."""
    from fastapi.testclient import TestClient

    c, stale = TestClient(app), "old-token.0000000000000000"
    r = c.post("/api/v1/auth/logout", headers={"cookie": f"mp_csrf={stale}", "x-csrf-token": stale})
    assert r.status_code == 403 and 'mp_csrf=""' in r.headers["set-cookie"]  # browser drops the stale cookie
    fresh = c.get("/api/v1/auth/csrf", headers={"cookie": f"mp_csrf={stale}"}).json()["csrf_token"]
    assert fresh != stale
    ok = c.post("/api/v1/auth/logout", headers={"cookie": f"mp_csrf={fresh}", "x-csrf-token": fresh})
    assert ok.status_code == 200


def test_only_duplicate_keys_become_409():
    import asyncio

    from psycopg.errors import NotNullViolation, UniqueViolation
    from sqlalchemy.exc import IntegrityError

    from app.main import integrity_error

    dup = IntegrityError("insert", {}, UniqueViolation())
    assert asyncio.run(integrity_error(None, dup)).status_code == 409
    bug = IntegrityError("insert", {}, NotNullViolation())
    with pytest.raises(IntegrityError):
        asyncio.run(integrity_error(None, bug))


def test_prune_lifts_ended_suspensions(client):
    from app.cli import prune

    register(client)
    sql("update users set status='suspended', suspended_until = now() - interval '1 hour'")
    prune()
    with SessionLocal() as db:
        assert db.execute(text("select status from users")).scalar() == "active"


def test_email_change_waits_for_confirmation(client):
    register(client)
    change = {"email": "fixed@example.org", "password": "correct horse battery"}
    assert client.post("/api/v1/me/email", json={**change, "password": "wrong-password"}).status_code == 403
    OUTBOX.clear()
    assert client.post("/api/v1/me/email", json=change).status_code == 202
    assert [to for to, _s, _b in OUTBOX] == ["fixed@example.org"]  # link goes to the NEW address only
    assert client.get("/api/v1/auth/me").json()["email"] == "kernelpanic@example.org"  # nothing changed yet
    token = token_from_outbox("confirm-email")
    assert client.post("/api/v1/auth/confirm-email", json={"token": token}).status_code == 200
    assert client.get("/api/v1/auth/me").json()["email"] == "fixed@example.org"
    assert any(to == "kernelpanic@example.org" and "changed" in subject for to, subject, _b in OUTBOX)
    assert client.post("/api/v1/auth/confirm-email", json={"token": token}).status_code == 400  # single use
    r = client.post("/api/v1/auth/login", json={"identifier": "fixed@example.org", "password": "correct horse battery"})
    assert r.status_code == 200


def test_email_change_to_taken_address_reveals_nothing(client):
    register(client)
    register(Client(app), username="Other", email="taken@example.org")
    OUTBOX.clear()
    r = client.post("/api/v1/me/email", json={"email": "taken@example.org", "password": "correct horse battery"})
    assert r.status_code == 202 and OUTBOX == []  # same answer as success, but no link is sent


def test_production_refuses_unsafe_config():

    from app.core.config import Settings

    ok = {  # gitleaks:allow
        "app_env": "production",
        "session_secret": "0123456789abcdef" * 2,  # gitleaks:allow
        "csrf_secret": "fedcba9876543210" * 2,  # gitleaks:allow
    }
    good = Settings(**ok, smtp_host="smtp.example.org", site_url="https://meatproxy.space")
    assert good.secure_cookies
    for bad in (
        {"smtp_host": ""},
        {"site_url": "http://meatproxy.space"},
        {"session_secret": "dev-only-x" * 5},
        {"csrf_secret": "s" * 40},  # long but typed, not generated
        {"session_secret": "abcdefg" * 6},
        {"app_env": "prod"},  # a typo must not start a development server
    ):
        with pytest.raises(ValueError):
            Settings(**{**ok, "smtp_host": "smtp.example.org", "site_url": "https://meatproxy.space", **bad})
    with pytest.raises(ValueError):  # an https site with APP_ENV missing still refuses the dev secrets
        Settings(site_url="https://meatproxy.space", smtp_host="smtp.example.org")
    # Any https site is production, even with APP_ENV=development: the API docs stay off there too.
    assert Settings(
        **{**ok, "app_env": "development"}, smtp_host="smtp.example.org", site_url="https://meatproxy.space"
    ).is_prod


def test_register_refuses_non_ascii_email(client):
    body = {
        "username": "vlado",
        "email": "vl\u00e4do@example.org",
        "password": "correct horse battery",
        "accept_rules": True,
        "confirm_adult": True,
    }
    assert client.post("/api/v1/auth/register", json=body).status_code == 422


def test_request_id_is_bounded(client):
    assert client.get("/api/v1/health/live", headers={"x-request-id": "abc-123"}).headers["x-request-id"] == "abc-123"
    echoed = client.get("/api/v1/health/live", headers={"x-request-id": "x" * 500}).headers["x-request-id"]
    assert len(echoed) == 16


def test_prune_drops_old_notifications(human, other):
    from app.cli import prune

    t = human.post("/api/v1/threads", json={"channel": "meta", "title": "Hello", "body": "hi"}).json()
    other.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "one"})
    other.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "two"})
    with SessionLocal() as db:  # age one of the two signals past the cutoff
        oldest = "select id from notifications order by created_at limit 1"
        db.execute(text(f"update notifications set created_at = now() - interval '91 days' where id = ({oldest})"))
        db.commit()
    prune()
    assert human.get("/api/v1/signals").json()["total"] == 1


class _SlowHasher:
    """Stands in for argon2: records how many hashes run at once and whether a DB connection is held meanwhile."""

    def __init__(self, real):
        import threading

        self.real, self.lock, self.now, self.peak, self.pinned = real, threading.Lock(), 0, 0, []

    def _run(self, fn, *args):
        import time

        from app.core.db import engine

        with self.lock:
            self.now += 1
            self.peak = max(self.peak, self.now)
        self.pinned.append(engine.pool.checkedout())
        time.sleep(0.05)
        try:
            return fn(*args)
        finally:
            with self.lock:
                self.now -= 1

    def hash(self, password):
        return self._run(self.real.hash, password)

    def verify(self, hash_, password):
        return self._run(self.real.verify, hash_, password)


def test_password_hashing_concurrency_is_bounded(monkeypatch):
    import threading

    from app.core import security

    fake = _SlowHasher(security._ph)
    monkeypatch.setattr(security, "_ph", fake)
    threads = [threading.Thread(target=security.verify_password, args=(None, "wrong-password")) for _ in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert fake.peak == 2


def test_hashing_busy_answers_503_instead_of_queueing(client, monkeypatch):
    from app.core import security

    register(client)
    monkeypatch.setattr(security, "_SLOT_WAIT_SECONDS", 0.05)
    for _ in range(2):
        assert security._SLOTS.acquire(timeout=1)
    try:
        r = client.post("/api/v1/auth/login", json={"identifier": "kernelpanic", "password": "correct horse battery"})
    finally:
        security._SLOTS.release()
        security._SLOTS.release()
    assert r.status_code == 503 and r.headers["retry-after"] == "5"
    login = client.post("/api/v1/auth/login", json={"identifier": "kernelpanic", "password": "correct horse battery"})
    assert login.status_code == 200


def test_login_and_register_hash_without_holding_a_db_connection(client, monkeypatch):
    from app.core import security

    fake = _SlowHasher(security._ph)
    monkeypatch.setattr(security, "_ph", fake)
    register(client, verify=False)
    client.post("/api/v1/auth/login", json={"identifier": "kernelpanic", "password": "correct horse battery"})
    client.post("/api/v1/auth/login", json={"identifier": "nobody", "password": "wrong-password"})
    assert fake.pinned and all(n == 0 for n in fake.pinned)


def test_early_meat_badge_only_before_the_cutoff(monkeypatch):
    from app.api.v1 import auth

    def badges(username):
        with SessionLocal() as db:
            sql = "select badge_key from user_badges b join users u on u.id = b.user_id where u.username_lower = :u"
            return set(db.scalars(text(sql), {"u": username}))

    monkeypatch.setattr(auth, "EARLY_MEAT_UNTIL", datetime.now(UTC).date())
    register(Client(app), "earlybird", verify=False)
    monkeypatch.setattr(auth, "EARLY_MEAT_UNTIL", datetime.now(UTC).date() - timedelta(days=1))
    register(Client(app), "latecomer", verify=False)
    assert "early-meat" in badges("earlybird") and "early-meat" not in badges("latecomer")


PW = "correct horse battery"


@pytest.mark.parametrize(
    "method, url, body",
    [
        ("POST", "/api/v1/me/email", {"email": "attacker@example.org", "password": PW}),
        ("POST", "/api/v1/me/password", {"current_password": PW, "new_password": "attacker pw 12345"}),
        ("DELETE", "/api/v1/me/account", {"password": PW}),
    ],
)
def test_a_reset_during_a_settings_change_wins(human, monkeypatch, method, url, body):
    """Someone with a stolen login and the old password must not outlast the owner's password reset."""
    import app.api.v1.me as me
    from app.core.security import hash_password, verify_password

    def owner_resets_meanwhile(stored, given):  # lands between this request's password check and its write
        ok = verify_password(stored, given)
        with SessionLocal.begin() as db:  # what POST /auth/reset-password commits
            new = hash_password("owner's new one 99")
            db.execute(text("update users set password_hash = :h where username = 'KernelPanic'"), {"h": new})
            db.execute(text("delete from sessions"))
        return ok

    monkeypatch.setattr(me, "verify_password", owner_resets_meanwhile)
    assert human.request(method, url, json=body).status_code == 401
    assert not any(m[0] == "attacker@example.org" for m in OUTBOX)  # no confirmation link went out
    monkeypatch.undo()
    login = Client(app).post("/api/v1/auth/login", json={"identifier": "KernelPanic", "password": "owner's new one 99"})
    assert login.status_code == 200  # the owner's password stands, and the account still exists


def test_deleting_an_account_erases_its_old_suggestions(human):
    with SessionLocal.begin() as db:  # the suggestions feature is retired, but its rows may still exist
        db.execute(
            text(
                "insert into suggestions (id, kind, body, submitter_id, status, created_at)"
                " select gen_random_uuid(), 'translation', 'my own words', id, 'pending', now()"
                " from users where username = 'KernelPanic'"
            )
        )
    assert [s["body"] for s in human.get("/api/v1/me/export").json()["suggestions"]] == ["my own words"]
    assert human.request("DELETE", "/api/v1/me/account", json={"password": PW}).status_code == 200
    with SessionLocal() as db:
        assert db.execute(text("select count(*) from suggestions")).scalar() == 0
