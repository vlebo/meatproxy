"""Regression tests for the 2026-11-30 security assessments: each test names the behaviour it protects."""

import threading
import time
from datetime import UTC, datetime

from sqlalchemy import text

from app.core.config import get_settings
from app.core.db import SessionLocal
from tests.conftest import (
    OUTBOX,
    Client,
    act,
    age_account,
    app,
    make_role,
    moderator,
    new_thread,
    register,
    sql,
    token_from_outbox,
)


def form_ts() -> int:
    return int(datetime.now(UTC).timestamp() * 1000) - 10_000


def test_password_change_voids_pending_email_change(client):
    register(client, password="old password 1234")
    change = {"email": "attacker@example.org", "password": "old password 1234"}
    assert client.post("/api/v1/me/email", json=change).status_code == 202
    queued = token_from_outbox("confirm-email")
    pw = {"current_password": "old password 1234", "new_password": "new password 5678"}
    assert client.post("/api/v1/me/password", json=pw).status_code == 200
    assert Client(app).post("/api/v1/auth/confirm-email", json={"token": queued}).status_code == 400


def test_owner_cannot_unhide_moderator_hidden_guestbook_entry(human, other):
    age_account("nullbyte")
    body = {"name": "x", "message": "rude entry", "website": "https://nullbyte.example", "form_ts": form_ts()}
    r = other.post("/api/v1/meat/KernelPanic/guestbook", json=body)
    assert r.status_code == 201, r.text
    entry = r.json()["id"]
    assert act(moderator(), "hide", "guestbook", entry).status_code == 200
    human.patch(f"/api/v1/me/guestbook/{entry}", json={"hidden": False})
    assert entry not in [e["id"] for e in Client(app).get("/api/v1/meat/KernelPanic/guestbook").json()["items"]]
    # The owner's own hide/unhide still works on entries a moderator left alone (tests/test_social.py covers it).


def test_moderation_refuses_deleted_accounts(client):
    register(client, "goner", "goner@example.org")
    wall = client.post("/api/v1/wall", json={"body": "about to leave"}).json()
    meat = int(client.get("/api/v1/auth/me").json()["meat_id"][5:])
    assert client.request("DELETE", "/api/v1/me/account", json={"password": "correct horse battery"}).status_code == 200
    mod = moderator()
    for action in ("warn", "restrict", "suspend", "unsuspend"):
        assert act(mod, action, "wall", wall["id"]).status_code == 422, action
    assert Client(app).get(f"/api/v1/meat/deleted_{meat}").status_code == 404


def test_restricted_member_cannot_use_other_write_paths(human, other):
    wall = other.post("/api/v1/wall", json={"body": "react to me"}).json()
    uid = moderator().get("/api/v1/admin/members?q=kernelpanic").json()["items"][0]["id"]
    assert act(moderator("mod2"), "restrict", "profile", uid, days=1).status_code == 200
    archive = {"title": "Restricted", "description": "a restricted submission", "category": "human-errors"}
    site = {
        "name": "Restricted",
        "description": "a restricted submission",
        "url": "https://r.example",
        "category": "blog",
    }
    assert human.post("/api/v1/archive/submissions", json=archive).status_code == 403
    assert human.post("/api/v1/webring/submissions", json=site).status_code == 403
    react = {"target_type": "wall", "target_id": wall["id"], "kind": "relatable"}
    assert human.post("/api/v1/reactions", json=react).status_code == 403


def test_new_accounts_cannot_publish_links_through_side_fields(human):
    assert human.patch("/api/v1/me/profile", json={"website": "https://spam.example"}).status_code == 422
    links = {"links": [{"label": "x", "url": "https://spam.example"}]}
    assert human.patch("/api/v1/me/profile", json=links).status_code == 422
    gb = {"name": "x", "message": "hello there", "website": "https://spam.example", "form_ts": form_ts()}
    assert human.post("/api/v1/guestbook", json=gb).status_code == 422
    age_account("KernelPanic")
    assert human.patch("/api/v1/me/profile", json={"website": "https://ok.example"}).status_code == 200


def test_reaction_cap_holds_under_concurrency(human):
    w = human.post("/api/v1/wall", json={"body": "race target"}).json()
    kinds = list(human.get("/api/v1/catalog").json()["reactions"])[:8]
    cookies = dict(human.cookies)

    def go(kind):
        c = Client(app)
        c.cookies.update(cookies)
        c.post("/api/v1/reactions", json={"target_type": "wall", "target_id": w["id"], "kind": kind})

    threads = [threading.Thread(target=go, args=(k,)) for k in kinds]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(human.get(f"/api/v1/wall/{w['number']}").json()["reactions"]["mine"]) <= 3


def test_chunked_body_over_limit_is_refused(client):
    def chunks():
        yield b'{"identifier": "x", "password": "'
        yield b"x" * 140_000  # over MAX_BODY (128 KB)
        yield b'"}'

    r = client.post("/api/v1/auth/login", content=chunks(), headers={"content-type": "application/json"})
    assert r.status_code == 413


def test_rate_limited_responses_say_when_to_retry(client):
    for _ in range(30):
        client.get("/api/v1/search?q=zz")
    r = client.get("/api/v1/search?q=zz")
    assert r.status_code == 429 and 1 <= int(r.headers["retry-after"]) <= 60
    sql(
        "update rate_limit_hits set at = at - interval '50 seconds'"
    )  # the hits are 50 s old now: room opens in about 10 s, not a full minute
    r = client.get("/api/v1/search?q=zz")
    assert r.status_code == 429 and int(r.headers["retry-after"]) <= 11


def test_a_slow_blocked_pattern_cannot_hang_posting(human):
    make_role("KernelPanic", "admin")
    slow = ["(a|aa)+$", "(a?){30}a{30}", "\\s*\\s*\\s*\\s*x", ".*.*.*=.*", "(?>(a+)+b)"]
    assert human.patch("/api/v1/admin/settings", json={"blocked_patterns": slow + ["spamword"]}).status_code == 200
    started = time.monotonic()
    r = human.post("/api/v1/threads", json={"channel": "meta", "title": "long", "body": "a" * 5000 + " " * 5000})
    # The time budget, not minutes of backtracking (refused: "(a?){30}a{30}" really matches the a's).
    assert r.status_code == 422 and time.monotonic() - started < 2
    # A pattern that times out must not switch off the ones after it.
    r = human.post("/api/v1/threads", json={"channel": "meta", "title": "spam", "body": "spamword " + "a" * 40 + "!"})
    assert r.status_code == 422


def test_replies_go_with_a_removed_transmission(human, other):
    parent = other.post("/api/v1/wall", json={"body": "parent transmission"}).json()
    reply = human.post(f"/api/v1/wall/{parent['number']}/replies", json={"body": "zebracorn reply"}).json()
    assert Client(app).get(f"/api/v1/wall/{reply['number']}").status_code == 200
    assert act(moderator(), "hide", "wall", parent["id"]).status_code == 200
    assert Client(app).get(f"/api/v1/wall/{reply['number']}").status_code == 404
    assert Client(app).get("/api/v1/search?q=zebracorn&kind=wall").json()["total"] == 0
    react = {"target_type": "wall", "target_id": reply["id"], "kind": "relatable"}
    assert human.post("/api/v1/reactions", json=react).status_code == 404


def test_prune_removes_only_stale_unverified_accounts(client):
    from app.cli import prune

    register(Client(app), "stale", "stale@example.org", verify=False)
    register(Client(app), "fresh", "fresh@example.org", verify=False)
    register(Client(app), "oldverified", "ov@example.org")
    age_account("stale", 8)
    age_account("oldverified", 8)
    prune()
    with SessionLocal() as db:
        left = set(db.scalars(text("select username_lower from users")))
    assert "stale" not in left and {"fresh", "oldverified"} <= left


def test_search_by_single_kind(human):  # found during retest: kind=replies/wall/profiles returned 500
    human.post("/api/v1/wall", json={"body": "zebracorn sighting"})
    for kind in ("threads", "replies", "wall", "profiles"):
        assert Client(app).get(f"/api/v1/search?q=zebracorn&kind={kind}").status_code == 200, kind
    assert Client(app).get("/api/v1/search?q=zebracorn&kind=wall").json()["total"] == 1


def test_csrf_token_is_bound_to_the_session(client):
    register(client)
    planted = Client(app).get("/api/v1/auth/csrf").json()["csrf_token"]  # signed-out token, e.g. set by another host
    victim = Client(app)
    victim.cookies.set("mp_session", client.cookies["mp_session"])
    victim.cookies.set("mp_csrf", planted)
    assert victim.post("/api/v1/wall", json={"body": "planted"}).status_code == 403
    assert client.post("/api/v1/wall", json={"body": "own token"}).status_code == 201  # rotated at sign-up
    client.post("/api/v1/auth/logout")
    login = {"identifier": "KernelPanic", "password": "correct horse battery"}
    assert client.post("/api/v1/auth/login", json=login).status_code == 200
    assert client.post("/api/v1/wall", json={"body": "after login"}).status_code == 201  # rotated again at login


def test_breached_passwords_are_refused(client, monkeypatch):
    monkeypatch.setattr("app.api.v1.auth.password_breached", lambda password: password == "password1234")
    body = {"username": "breach", "email": "b@example.org", "accept_rules": True, "confirm_adult": True}
    assert client.post("/api/v1/auth/register", json={**body, "password": "password1234"}).status_code == 422
    register(client, "breach", "b@example.org")
    pw = {"current_password": "correct horse battery", "new_password": "password1234"}
    assert client.post("/api/v1/me/password", json=pw).status_code == 422
    client.post("/api/v1/auth/forgot-password", json={"email": "b@example.org"})
    tok = token_from_outbox("reset-password")
    assert (
        client.post("/api/v1/auth/reset-password", json={"token": tok, "password": "password1234"}).status_code == 422
    )
    ok = {"token": tok, "password": "a much better password"}
    assert client.post("/api/v1/auth/reset-password", json=ok).status_code == 200  # token not used up by the refusal


def test_breach_lookup_sends_only_a_prefix_and_fails_open(monkeypatch):
    import hashlib
    import io

    from app.core import security

    digest = hashlib.sha1(b"password1234").hexdigest().upper()
    seen = []

    def fake(req, timeout):
        seen.append(req.full_url)
        return io.BytesIO(f"{digest[5:]}:42\r\n{'0' * 35}:0\r\n".encode())

    monkeypatch.setattr(security.urllib.request, "urlopen", fake)
    assert security.password_breached("password1234") is True
    assert seen[0].endswith("/range/" + digest[:5]) and digest[5:] not in seen[0]
    assert security.password_breached("something else entirely") is False

    def down(req, timeout):
        raise TimeoutError

    monkeypatch.setattr(security.urllib.request, "urlopen", down)
    monkeypatch.setitem(security.CHECK_UNAVAILABLE, "total", 0)
    assert security.password_breached("password1234") is False
    assert security.CHECK_UNAVAILABLE["total"] == 1  # failing open is counted in /api/v1/metrics

    monkeypatch.setattr(get_settings(), "pwned_check", False)  # offline installs: no outbound call at all
    monkeypatch.setattr(security.urllib.request, "urlopen", fake)
    seen.clear()
    assert security.password_breached("password1234") is False and seen == []
    assert security.CHECK_UNAVAILABLE["total"] == 1


# ---------------------------------------------------------------- second assessment round


def test_email_change_voids_reset_links_sent_to_the_old_address(client):
    register(client)
    client.post("/api/v1/auth/forgot-password", json={"email": "kernelpanic@example.org"})
    old_reset = token_from_outbox("reset-password")
    change = {"email": "new@example.org", "password": "correct horse battery"}
    assert client.post("/api/v1/me/email", json=change).status_code == 202
    assert (
        client.post("/api/v1/auth/confirm-email", json={"token": token_from_outbox("confirm-email")}).status_code == 200
    )
    r = Client(app).post("/api/v1/auth/reset-password", json={"token": old_reset, "password": "attacker pass 123"})
    assert r.status_code == 400


def test_a_new_reset_request_keeps_the_live_link(client):
    register(client)
    client.post("/api/v1/auth/forgot-password", json={"email": "kernelpanic@example.org"})
    first = token_from_outbox("reset-password")
    Client(app).post("/api/v1/auth/forgot-password", json={"email": "kernelpanic@example.org"})  # a stranger
    second = token_from_outbox("reset-password")
    assert second != first  # a lost email can be re-sent
    ok = {"token": first, "password": "a fresh password 1"}
    assert Client(app).post("/api/v1/auth/reset-password", json=ok).status_code == 200  # the first still works
    again = {"token": second, "password": "a fresh password 2"}
    assert Client(app).post("/api/v1/auth/reset-password", json=again).status_code == 400  # a reset spends them all


def test_reset_endpoint_checks_the_token_first_and_is_throttled(client, monkeypatch):
    calls = []
    monkeypatch.setattr("app.api.v1.auth.password_breached", lambda p: calls.append(p) or False)
    codes = [
        client.post("/api/v1/auth/reset-password", json={"token": "x" * 20, "password": f"guess no {i}"}).status_code
        for i in range(21)
    ]
    assert calls == [] and set(codes[:20]) == {400} and codes[20] == 429


def test_unverified_accounts_cannot_report_appeal_or_check_in(client, other):
    register(client, "throwaway", "t@example.org", verify=False)
    w = other.post("/api/v1/wall", json={"body": "target"}).json()
    report = {"target_type": "wall", "target_id": w["id"], "category": "spam"}
    assert client.post("/api/v1/reports", json=report).status_code == 403
    assert client.post("/api/v1/appeals", json={"body": "never sanctioned, appealing"}).status_code == 403
    status = next(iter(Client(app).get("/api/v1/catalog").json()["checkin_statuses"]))
    assert client.put("/api/v1/daily/checkin", json={"status": status}).status_code == 403
    assert Client(app).get("/api/v1/network/statistics").json()["registered_humans"] == 1  # only nullbyte


def test_parallel_appeals_open_only_one(human):
    cookies = dict(human.cookies)
    bar = threading.Barrier(6)

    def go():
        c = Client(app)
        c.cookies.update(cookies)
        bar.wait()
        c.post("/api/v1/appeals", json={"body": "please reconsider, parallel"})

    ts = [threading.Thread(target=go) for _ in range(6)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    with SessionLocal() as db:
        assert db.execute(text("select count(*) from moderation_appeals where status = 'open'")).scalar() == 1


def test_double_delete_decrements_reply_count_once(human, other):
    t = human.post("/api/v1/threads", json={"channel": "meta", "title": "race", "body": "x"}).json()
    cookies = dict(other.cookies)
    for _ in range(5):
        rid = other.post(f"/api/v1/threads/{t['slug']}/replies", json={"body": "victim"}).json()["id"]
        before = Client(app).get(f"/api/v1/threads/{t['slug']}").json()["reply_count"]
        bar = threading.Barrier(2)

        def go(bar=bar, rid=rid):
            c = Client(app)
            c.cookies.update(cookies)
            bar.wait()
            c.delete(f"/api/v1/replies/{rid}")

        ts = [threading.Thread(target=go) for _ in range(2)]
        [x.start() for x in ts]
        [x.join() for x in ts]
        assert Client(app).get(f"/api/v1/threads/{t['slug']}").json()["reply_count"] == before - 1


def test_deleting_erases_the_text(client):
    register(client, "leaver", "l@example.org")
    t = client.post("/api/v1/threads", json={"channel": "meta", "title": "my secret", "body": "secret body"}).json()
    r = client.post(f"/api/v1/threads/{t['slug']}/replies", json={"body": "secret reply"}).json()
    w = client.post("/api/v1/wall", json={"body": "secret wall"}).json()
    client.delete(f"/api/v1/replies/{r['id']}")
    client.delete(f"/api/v1/wall/{w['number']}")
    client.request("DELETE", "/api/v1/me/account", json={"password": "correct horse battery", "delete_content": True})
    with SessionLocal() as db:
        dump = " ".join(
            str(v)
            for q in (
                "select title || body_md || body_html || slug from threads",
                "select body_md || body_html from replies",
                "select body from wall_posts",
            )
            for v in db.execute(text(q)).scalars()
        )
    assert "secret" not in dump


def test_daily_response_can_be_deleted(human):
    from datetime import UTC, datetime

    assert human.put("/api/v1/daily/response", json={"body": "my answer"}).status_code == 200
    day = datetime.now(UTC).date().isoformat()
    assert human.delete(f"/api/v1/daily/response?day={day}").status_code == 200
    assert Client(app).get("/api/v1/daily").json()["responses"]["total"] == 0


def test_a_hidden_daily_answer_stays_moderated(human, other):
    other.put("/api/v1/daily/response", json={"body": "spammy answer"})
    sql("update daily_responses set visibility = 'hidden'")
    day = datetime.now(UTC).date().isoformat()
    assert other.delete(f"/api/v1/daily/response?day={day}").status_code == 404
    with SessionLocal() as db:
        assert db.execute(text("select count(*) from daily_responses")).scalar() == 1


def test_deleting_a_thread_takes_its_title_out_of_signals(human, other):
    t = human.post("/api/v1/threads", json={"channel": "meta", "title": "Secret plans", "body": "x"}).json()
    other.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "nice"})
    assert "Secret plans" in str(human.get("/api/v1/signals").json())
    assert human.delete(f"/api/v1/threads/{t['slug']}").status_code == 200
    assert "Secret plans" not in str(human.get("/api/v1/signals").json())


def test_account_deletion_scrubs_old_audit_rows_naming_the_user(human):
    with SessionLocal() as db:
        db.execute(
            text("""insert into audit_events (id, event, details, created_at)
                           values (gen_random_uuid(), 'role_changed', '{"user": "KernelPanic", "new": "moderator"}',
                           now())""")
        )
        db.commit()
    assert human.request("DELETE", "/api/v1/me/account", json={"password": "correct horse battery"}).status_code == 200
    with SessionLocal() as db:
        dump = str(db.execute(text("select details::text from audit_events")).scalars().all())
    assert "KernelPanic" not in dump and "user_id" in dump


def test_retrying_an_open_appeal_does_not_use_up_the_quota(human):
    assert human.post("/api/v1/appeals", json={"body": "Please reconsider, I was only fixing DNS."}).status_code == 201
    for _ in range(4):  # more than the daily limit of 3: each is "already open", not "too many"
        assert human.post("/api/v1/appeals", json={"body": "Please reconsider again."}).status_code == 409


def test_link_rules_see_scheme_relative_and_uppercase_links(human):
    for body in ("[x](//spam.example)", "[y](HTTPS://spam.example)", "<HTTP://spam.example>", "see //spam.example"):
        r = human.post("/api/v1/threads", json={"channel": "meta", "title": "links", "body": body})
        assert r.status_code == 422, body  # new account: no links yet
    assert (
        human.post(
            "/api/v1/threads",
            json={
                "channel": "meta",
                "title": "fine",
                "body": "a // b, x/y//z, `//TODO: fix`, [that](/meatspace/thread/1) and [this](#r-1)",
            },
        ).status_code
        == 201
    )


def test_numeric_settings_are_bounded(human):
    make_role("KernelPanic", "admin")
    assert human.patch("/api/v1/admin/settings", json={"wall_posts_per_hour": 10**12}).status_code == 422


def test_authors_cannot_delete_moderated_replies(human, other):
    t = human.post("/api/v1/threads", json={"channel": "meta", "title": "mod", "body": "x"}).json()
    r = other.post(f"/api/v1/threads/{t['slug']}/replies", json={"body": "abusive"}).json()
    mod = moderator()
    assert act(mod, "hide", "reply", r["id"]).status_code == 200
    assert other.delete(f"/api/v1/replies/{r['id']}").status_code == 404
    assert act(mod, "restore", "reply", r["id"]).status_code == 200


def test_restore_never_publishes_unreviewed_items(human):
    human.post("/api/v1/quotes/submissions", json={"body": "pending quote text"})
    with SessionLocal() as db:
        qid = str(db.execute(text("select id from quotes")).scalar())
    mod = moderator()
    assert act(mod, "restore", "quote", qid).status_code == 422
    assert act(mod, "hide", "quote", qid).status_code == 200
    restorable = lambda: [a["restorable"] for a in mod.get("/api/v1/admin/moderation/history").json()["items"]]  # noqa: E731
    assert restorable() == [True]  # the history offers Restore while the quote is hidden ...
    assert act(mod, "restore", "quote", qid).status_code == 200
    assert restorable() == [False, False]  # ... and no longer once it is back


def test_paused_webring_refuses_submissions(human):
    age_account("KernelPanic")
    make_role("KernelPanic", "admin")
    human.patch("/api/v1/admin/settings", json={"webring_enabled": False})
    site = {"name": "Paused", "description": "while paused", "url": "https://p.example", "category": "blog"}
    assert human.post("/api/v1/webring/submissions", json=site).status_code == 403


def test_profile_json_is_bounded_and_text_follows_the_rules(human):
    assert human.patch("/api/v1/me/preferences", json={"signal_prefs": {"k1": True}}).status_code == 422
    assert human.patch("/api/v1/me/preferences", json={"signal_prefs": {"guestbook": False}}).status_code == 200
    from app.core.catalog import SELF_BADGES

    one = sorted(SELF_BADGES)[0]
    assert human.patch("/api/v1/me/profile", json={"self_badges": [one, one]}).status_code == 422
    admin = register(Client(app), "theadmin", "adm@example.org")
    make_role("theadmin", "admin")
    admin.patch("/api/v1/admin/settings", json={"blocked_patterns": ["spamword"]})
    assert human.patch("/api/v1/me/profile", json={"signature": "buy spamword"}).status_code == 422


def test_moderators_cannot_lift_suspensions_or_touch_admin_content(human, other):
    make_role("KernelPanic", "admin")
    w = human.post("/api/v1/wall", json={"body": "admin post"}).json()
    mod = moderator()
    assert act(mod, "hide", "wall", w["id"]).status_code == 403
    own = mod.post("/api/v1/wall", json={"body": "my own"}).json()
    assert act(mod, "hide", "wall", own["id"]).status_code == 200
    uid = mod.get("/api/v1/admin/members?q=nullbyte").json()["items"][0]["id"]
    assert act(mod, "suspend", "profile", uid).status_code == 200
    assert act(mod, "unsuspend", "profile", uid).status_code == 403
    assert act(human, "unsuspend", "profile", uid).status_code == 200


def test_export_covers_everything_about_you(human, other):
    t = human.post("/api/v1/threads", json={"channel": "production-is-down", "title": "Mine", "body": "x"}).json()
    r = human.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "my reply"}).json()
    theirs = other.post(
        "/api/v1/threads", json={"channel": "production-is-down", "title": "Theirs", "body": "y"}
    ).json()
    reaction = {"target_type": "thread", "target_id": theirs["id"], "kind": "needs-coffee"}
    r2 = human.post("/api/v1/reactions", json=reaction)
    assert r2.status_code in (200, 201), r2.text
    human.put("/api/v1/daily/response", json={"body": "my answer"})
    human.put(f"/api/v1/threads/{t['id']}/bookmark")
    other.post("/api/v1/meat/KernelPanic/guestbook", json={"name": "x", "message": "hi there", "form_ts": form_ts()})
    data = human.get("/api/v1/me/export").json()
    assert data["threads"][0]["id"] == t["id"]
    assert data["replies"][0] == {**data["replies"][0], "id": r["id"], "thread_id": t["id"], "body": "my reply"}
    assert data["reactions"] == [reaction]
    assert data["daily_responses"][0]["body"] == "my answer" and data["daily_responses"][0]["question_id"]
    assert data["bookmarks"] == [t["id"]]
    assert data["guestbook_entries_received"][0]["message"] == "hi there"
    assert any("signed your guestbook" in n["text"] for n in data["notifications"])
    for key in ("subscriptions", "reports_filed", "appeals"):
        assert key in data


def test_parallel_first_posts_are_both_kept(human):  # award() race
    cookies = dict(human.cookies)
    bar = threading.Barrier(2)
    codes = []

    def go():
        c = Client(app)
        c.cookies.update(cookies)
        bar.wait()
        codes.append(c.post("/api/v1/wall", json={"body": "first!"}).status_code)

    ts = [threading.Thread(target=go) for _ in range(2)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert codes == [201, 201]


def test_site_guestbook_duplicate_check_ignores_personal_guestbooks(human, other):
    entry = {"name": "x", "message": "Hello from Berlin!", "form_ts": form_ts()}
    assert other.post("/api/v1/meat/KernelPanic/guestbook", json=entry).status_code == 201
    assert Client(app).post("/api/v1/guestbook", json=entry).status_code == 201


# ---------------------------------------------------------------- 2026-12-02 audit


def test_null_preferences_and_profile_lists_are_not_stored(human, other):
    assert human.patch("/api/v1/me/preferences", json={"signal_prefs": None, "theme": None}).status_code == 200
    assert human.patch("/api/v1/me/profile", json={"interests": None, "links": None}).status_code == 200
    thread = human.post(
        "/api/v1/threads", json={"channel": "production-is-down", "title": "Still here", "body": "yes"}
    ).json()
    assert other.post(f"/api/v1/threads/{thread['id']}/replies", json={"body": "hello"}).status_code == 201
    assert Client(app).get("/api/v1/meat?interest=dns").status_code == 200
    with SessionLocal() as db:  # JSON columns would store a JSON null, which NOT NULL does not catch
        row = db.execute(text("select theme, signal_prefs::text, interests::text, links::text from profiles")).all()
    assert all(r[0] and "null" not in r[1:] for r in row)


def test_unverified_cannot_subscribe(client, human):
    thread = human.post("/api/v1/threads", json={"channel": "production-is-down", "title": "Subs", "body": "x"}).json()
    register(client, "unverified", "unverified@example.org", verify=False)
    assert client.put(f"/api/v1/threads/{thread['id']}/subscription").status_code == 403


def test_search_wall_within_a_channel_is_empty_not_an_error(client):
    r = client.get("/api/v1/search?q=hello&kind=wall&channel=production-is-down")
    assert r.status_code == 200 and r.json()["items"] == []


def test_anonymous_guestbook_obeys_the_blocklist(human):
    make_role("KernelPanic", "admin")
    assert human.patch("/api/v1/admin/settings", json={"blocked_patterns": ["viagra"]}).status_code == 200
    body = {"name": "visitor", "message": "cheap viagra here", "form_ts": form_ts()}
    assert Client(app).post("/api/v1/guestbook", json=body).status_code == 422


def test_approve_does_not_republish_an_entry_the_owner_hid(human, other):
    body = {"name": "x", "message": "hello owner", "form_ts": form_ts()}
    entry = other.post("/api/v1/meat/KernelPanic/guestbook", json=body).json()["id"]
    assert human.patch(f"/api/v1/me/guestbook/{entry}", json={"hidden": True}).status_code == 200
    assert act(moderator(), "approve", "guestbook", entry).status_code == 422


def test_whitespace_only_posts_are_refused(human):
    assert human.post("/api/v1/wall", json={"body": "   "}).status_code == 422
    r = human.post("/api/v1/threads", json={"channel": "production-is-down", "title": "    ", "body": "x"})
    assert r.status_code == 422


def test_account_deletion_removes_signals_naming_the_account(human, other):
    body = {"name": "x", "message": "was here", "form_ts": form_ts()}
    assert other.post("/api/v1/meat/KernelPanic/guestbook", json=body).status_code == 201
    assert any("nullbyte" in s["text"] for s in human.get("/api/v1/signals").json()["items"])
    assert other.request("DELETE", "/api/v1/me/account", json={"password": "correct horse battery"}).status_code == 200
    assert not any("nullbyte" in s["text"] for s in human.get("/api/v1/signals").json()["items"])


def test_disabled_reactions_must_be_known_names(human):
    make_role("KernelPanic", "admin")
    for bad in ([{"a": 1}], ["no-such-reaction"]):
        assert human.patch("/api/v1/admin/settings", json={"disabled_reactions": bad}).status_code == 422
    assert Client(app).get("/api/v1/catalog").status_code == 200


def test_huge_item_numbers_are_not_found(client):
    for path in ("archive", "quotes", "wall"):
        assert client.get(f"/api/v1/{path}/2147483648").status_code in (404, 422), path


def test_blocklist_covers_profile_urls(human):
    make_role("KernelPanic", "admin")
    assert human.patch("/api/v1/admin/settings", json={"blocked_patterns": ["casino-spam"]}).status_code == 200
    make_role("KernelPanic", "member")
    age_account("KernelPanic")
    assert human.patch("/api/v1/me/profile", json={"website": "https://casino-spam.com/"}).status_code == 422
    links = {"links": [{"label": "x", "url": "https://casino-spam.com/x"}]}
    assert human.patch("/api/v1/me/profile", json=links).status_code == 422
    assert human.patch("/api/v1/me/profile", json={"website": "https://fine.example/"}).status_code == 200


def test_account_deletion_removes_open_appeals_and_keeps_decisions(human):
    assert human.post("/api/v1/appeals", json={"body": "my first appeal text"}).status_code == 201
    sql("update moderation_appeals set status = 'upheld'")
    assert human.post("/api/v1/appeals", json={"body": "please reconsider my case"}).status_code == 201
    assert human.request("DELETE", "/api/v1/me/account", json={"password": "correct horse battery"}).status_code == 200
    with SessionLocal() as db:
        rows = db.execute(text("select status, body from moderation_appeals")).all()
    assert [tuple(r) for r in rows] == [("upheld", "")]  # the decision stays, the member's words go


def test_daily_answer_for_a_past_day_is_refused(human):
    r = human.put("/api/v1/daily/response", json={"body": "late answer", "day": "2020-01-01"})
    assert r.status_code == 409
    assert human.put("/api/v1/daily/checkin", json={"status": "operational", "day": "2020-01-01"}).status_code == 409


def test_unverified_accounts_have_no_public_guestbook(client, other):
    register(client, "spambot99", "spambot99@example.org", verify=False)
    assert Client(app).get("/api/v1/meat/spambot99/guestbook").status_code == 404
    body = {"name": "x", "message": "hello bot", "form_ts": form_ts()}
    assert other.post("/api/v1/meat/spambot99/guestbook", json=body).status_code == 404
    assert client.get("/api/v1/meat/spambot99/guestbook").status_code == 200  # the owner still sees it


def test_whitespace_only_submissions_are_refused(human):
    age_account("KernelPanic")
    assert human.post("/api/v1/quotes/submissions", json={"body": " " * 12}).status_code == 422
    archive = {"title": "   ", "url": "https://a.example", "description": " " * 10, "category": "human-errors"}
    ok = {
        "title": "A real title",
        "url": "https://a.example",
        "description": "a real description",
        "category": "human-errors",
    }
    assert (
        human.post("/api/v1/archive/submissions", json=ok).status_code == 201
    )  # the case above fails on whitespace only
    assert human.post("/api/v1/archive/submissions", json=archive).status_code == 422


def test_daily_history_day_is_paginated(human, other):
    from datetime import timedelta

    from app.api.v1.social import today

    day = today() - timedelta(days=1)
    with SessionLocal.begin() as db:
        qid = db.execute(text("select id from daily_questions limit 1")).scalar()
        for i, uid in enumerate(db.execute(text("select id from users")).scalars()):
            db.execute(
                text(
                    "insert into daily_responses (id, user_id, day, question_id, body, visibility, created_at)"
                    " values (gen_random_uuid(), :u, :d, :q, :b, 'visible', now() - make_interval(secs => :i))"
                ),
                {"u": uid, "d": day, "q": qid, "b": f"answer {i}", "i": i},
            )
    pages = [Client(app).get(f"/api/v1/daily/history/{day}?page={p}&per_page=1").json()["responses"] for p in (1, 2)]
    assert pages[0]["total"] == 2 and pages[0]["pages"] == 2
    assert len(pages[0]["items"]) == len(pages[1]["items"]) == 1
    assert pages[0]["items"][0]["body"] != pages[1]["items"][0]["body"]


def test_profile_links_without_url_are_dropped(human):
    age_account("KernelPanic")
    links = {"links": [{"label": "Blog", "url": ""}, {"label": "Site", "url": "https://ok.example/"}]}
    assert human.patch("/api/v1/me/profile", json=links).status_code == 200
    assert [link["label"] for link in Client(app).get("/api/v1/meat/KernelPanic").json()["links"]] == ["Site"]


def test_deleting_an_account_named_like_a_system_word_keeps_others_signals(human, client, other):
    thread = human.post("/api/v1/threads", json={"channel": "production-is-down", "title": "Mine", "body": "x"}).json()
    assert other.put(f"/api/v1/threads/{thread['id']}/subscription").status_code == 200
    assert human.post(f"/api/v1/threads/{thread['id']}/replies", json={"body": "ping"}).status_code == 201
    assert any(s["text"].startswith("New reply") for s in other.get("/api/v1/signals").json()["items"])
    new = register(Client(app), "New", "new@example.org")
    assert new.request("DELETE", "/api/v1/me/account", json={"password": "correct horse battery"}).status_code == 200
    assert any(s["text"].startswith("New reply") for s in other.get("/api/v1/signals").json()["items"])


def test_admin_lists_and_channel_positions_are_bounded(human):
    make_role("KernelPanic", "admin")
    for path in ("reports", "moderation/history", "members", "audit"):
        assert human.get(f"/api/v1/admin/{path}?page=100000000000000000000").status_code == 422, path
    ch = {"slug": "big-pos", "name": "Big", "description": "x", "position": 2**40}
    assert human.put("/api/v1/admin/channels", json=ch).status_code == 422


def test_blocklist_covers_webring_and_archive_urls(human):
    make_role("KernelPanic", "admin")
    assert human.patch("/api/v1/admin/settings", json={"blocked_patterns": ["casino-spam"]}).status_code == 200
    make_role("KernelPanic", "member")
    age_account("KernelPanic")
    site = {"name": "Spam", "description": "totally a blog", "url": "https://casino-spam.com/", "category": "blog"}
    assert human.post("/api/v1/webring/submissions", json=site).status_code == 422
    entry = {
        "title": "Spam",
        "url": "https://casino-spam.com/",
        "description": "a real description",
        "category": "human-errors",
    }
    assert human.post("/api/v1/archive/submissions", json=entry).status_code == 422


def test_blank_display_name_is_stored_as_none(human):
    assert human.patch("/api/v1/me/profile", json={"display_name": "   "}).status_code == 200
    assert Client(app).get("/api/v1/meat/KernelPanic").json()["display_name"] is None


def test_moderator_deletion_removes_their_escalation_notices(human, other):
    make_role("KernelPanic", "admin")
    w = human.post("/api/v1/wall", json={"body": "target"}).json()
    assert (
        other.post(
            "/api/v1/reports", json={"target_type": "wall", "target_id": w["id"], "category": "spam"}
        ).status_code
        == 201
    )
    report = human.get("/api/v1/admin/reports").json()["items"][0]["id"]
    mod = moderator()
    assert act(mod, "escalate", "report", report).status_code == 200
    escalated = lambda: [s for s in human.get("/api/v1/signals").json()["items"] if "escalated" in s["text"]]  # noqa: E731
    assert escalated()
    assert mod.request("DELETE", "/api/v1/me/account", json={"password": "correct horse battery"}).status_code == 200
    assert not escalated()


# ---------------------------------------------------------------- 2026-12-02 sweep


def test_moderators_cannot_reject_or_move_staff_content(human):
    make_role("KernelPanic", "admin")
    age_account("KernelPanic")
    assert human.post("/api/v1/quotes/submissions", json={"body": "an admin quote, long enough"}).status_code == 201
    quote = human.get("/api/v1/admin/queue/quotes").json()[0]["id"]
    assert act(human, "approve", "quote", quote).status_code == 200
    t = human.post("/api/v1/threads", json={"channel": "production-is-down", "title": "Admin's", "body": "x"}).json()
    mod = moderator()
    assert act(mod, "reject", "quote", quote).status_code == 403
    assert act(mod, "move", "thread", t["id"], channel="meta").status_code == 403


def test_moderators_cannot_lock_staff_threads_or_unlock_their_own(human):
    make_role("KernelPanic", "admin")
    mod = moderator()
    theirs = human.post("/api/v1/threads", json={"channel": "meta", "title": "Admin's", "body": "x"}).json()
    own = mod.post("/api/v1/threads", json={"channel": "meta", "title": "Mod's", "body": "x"}).json()
    assert act(mod, "lock", "thread", theirs["id"]).status_code == 403
    assert act(mod, "unpin", "thread", theirs["id"]).status_code == 403
    assert act(mod, "lock", "thread", own["id"]).status_code == 200  # their own: fine
    assert act(human, "lock", "thread", own["id"]).status_code == 200
    assert act(mod, "unlock", "thread", own["id"]).status_code == 403  # would overrule the administrator
    assert act(human, "pin", "thread", own["id"]).status_code == 200
    assert act(mod, "unpin", "thread", own["id"]).status_code == 403  # same: an admin pinned it


def test_taken_usernames_do_not_use_up_the_signup_limit(human):
    c = Client(app)
    for _ in range(4):  # more than the 3-per-hour email limit
        body = {"username": "KernelPanic", "email": "fresh@example.org", "password": "correct horse battery"}
        r = c.post("/api/v1/auth/register", json={**body, "accept_rules": True, "confirm_adult": True})
        assert r.status_code == 409
    register(c, "freshhuman", "fresh@example.org")


def test_login_racing_a_password_reset_gets_no_session(human, monkeypatch):
    from app.api.v1 import auth

    real = auth.verify_password

    def reset_meanwhile(stored, password):
        ok = real(stored, password)
        sql(
            "update users set password_hash = 'changed' where username = 'KernelPanic'"
        )  # the owner resets while this login is still hashing
        return ok

    monkeypatch.setattr(auth, "verify_password", reset_meanwhile)
    attacker = Client(app)
    r = attacker.post("/api/v1/auth/login", json={"identifier": "KernelPanic", "password": "correct horse battery"})
    assert r.status_code == 401
    assert attacker.get("/api/v1/auth/me").json().get("authenticated") is not True


def test_directory_interest_filter_matches_in_the_database(human, other):
    assert human.patch("/api/v1/me/profile", json={"interests": ["Linux", "coffee"]}).status_code == 200
    assert other.patch("/api/v1/me/profile", json={"interests": ["dns"]}).status_code == 200
    names = lambda i: [u["username"] for u in Client(app).get(f"/api/v1/meat?interest={i}").json()["items"]]  # noqa: E731
    assert names("linux") == ["KernelPanic"]
    assert names("DNS") == ["nullbyte"]
    assert names("lin") == []


def test_directory_search_treats_underscore_literally(human, other):
    register(Client(app), "a_b", "ab@example.org")
    register(Client(app), "axb", "axb@example.org")
    names = [u["username"] for u in Client(app).get("/api/v1/meat?q=a_b").json()["items"]]
    assert names == ["a_b"]


def test_moderators_cannot_shorten_suspensions_or_restrictions(human, other):
    make_role("KernelPanic", "admin")
    uid = human.get("/api/v1/admin/members?q=nullbyte").json()["items"][0]["id"]
    assert act(human, "restrict", "profile", uid, days=3650).status_code == 200
    mod = moderator()
    assert act(mod, "restrict", "profile", uid, days=1).status_code == 403
    assert act(human, "suspend", "profile", uid).status_code == 200
    assert act(mod, "suspend", "profile", uid, days=1).status_code == 403


def test_email_change_mails_are_capped_per_recipient(client):
    for i in range(4):
        c = register(Client(app), f"flooder{i}", f"flooder{i}@example.org")
        r = c.post("/api/v1/me/email", json={"email": "victim@example.org", "password": "correct horse battery"})
        assert r.status_code == (202 if i < 3 else 429), (i, r.text)


def test_own_wall_reply_can_be_deleted_under_a_deleted_post(human, other):
    post = human.post("/api/v1/wall", json={"body": "parent"}).json()
    reply = other.post(f"/api/v1/wall/{post['id']}/replies", json={"body": "my reply"}).json()
    assert human.delete(f"/api/v1/wall/{post['id']}").status_code == 200
    assert other.delete(f"/api/v1/wall/{reply['id']}").status_code == 200


def test_own_thread_can_be_deleted_in_a_disabled_channel(human):
    t = human.post("/api/v1/threads", json={"channel": "meta", "title": "Bye", "body": "x"}).json()
    sql("update channels set enabled = false where slug = 'meta'")
    assert human.delete(f"/api/v1/threads/{t['id']}").status_code == 200
    assert Client(app).get(f"/api/v1/threads/{t['id']}").status_code == 404


def test_a_suspended_favourite_can_be_removed(human, other):
    assert human.put("/api/v1/me/favourites/nullbyte").status_code == 200
    make_role("KernelPanic", "admin")
    uid = human.get("/api/v1/admin/members?q=nullbyte").json()["items"][0]["id"]
    assert act(human, "suspend", "profile", uid).status_code == 200
    assert human.put("/api/v1/me/favourites/nullbyte?on=false").json() == {"favourited": False}


def test_search_links_replies_to_their_page(human, other):
    t = human.post("/api/v1/threads", json={"channel": "production-is-down", "title": "Long", "body": "x"}).json()
    with SessionLocal() as db:  # 35 replies; only the last one matches
        for i in range(35):
            db.execute(
                text(
                    "insert into replies (id, thread_id, author_id, body_md, body_html, created_at, visibility)"
                    " select gen_random_uuid(), :t, id, :b, :b, clock_timestamp(), 'visible'"
                    " from users where username_lower = 'nullbyte'"
                ),
                {"t": t["id"], "b": "zanzibar" if i == 34 else f"filler {i}"},
            )
        db.commit()
    hit = Client(app).get("/api/v1/search?q=zanzibar&kind=replies").json()["items"][0]
    assert "?page=2#r-" in hit["url"]


def test_hidden_daily_answer_is_not_offered_for_editing(human):
    assert human.put("/api/v1/daily/response", json={"body": "my answer"}).status_code == 200
    sql("update daily_responses set visibility = 'hidden'")
    mine = human.get("/api/v1/daily").json()["mine"]
    assert mine["response"] is None and mine["response_hidden"] is True
    assert human.put("/api/v1/daily/response", json={"body": "edited"}).status_code == 409


def test_moderator_can_suspend_again_after_a_suspension_ended(human, other):
    make_role("KernelPanic", "admin")
    uid = human.get("/api/v1/admin/members?q=nullbyte").json()["items"][0]["id"]
    assert act(human, "suspend", "profile", uid, days=1).status_code == 200
    with SessionLocal() as db:  # it ran out, but nullbyte hasn't been back yet
        db.execute(text("update users set suspended_until = now() - interval '1 hour' where username_lower='nullbyte'"))
        db.commit()
    assert act(moderator(), "suspend", "profile", uid, days=7).status_code == 200


def test_suspended_favourites_do_not_count_toward_the_cap(human):
    from app.core.catalog import MAX_FAVOURITES

    names = [f"fav{i}" for i in range(MAX_FAVOURITES)]
    for n in names:
        with SessionLocal() as db:
            db.execute(text("DELETE FROM rate_limit_hits"))  # registration is limited per IP
            db.commit()
        register(Client(app), n, f"{n}@example.org")
        assert human.put(f"/api/v1/me/favourites/{n}").status_code == 200
    sql("update users set status = 'suspended' where username_lower = 'fav0'")
    sql("DELETE FROM rate_limit_hits")
    register(Client(app), "newfav", "newfav@example.org")
    assert human.put("/api/v1/me/favourites/newfav").status_code == 200


# ---------------------------------------------------------------- 2026-12-02 sweep 2


def test_scheme_only_links_count_as_links(human):
    from app.core.markdown import count_links

    for body in ("[buy](http:evil.com)", "<http:evil.com>", "[x](HTTP:evil.com/buy)", "[x](http:/evil.com)"):
        assert count_links(body) == 1, body
    assert count_links("[thread](/meatspace/thread/1) [reply](#r-1)") == 0


def test_usernames_obey_the_blocklist(human):
    make_role("KernelPanic", "admin")
    assert human.patch("/api/v1/admin/settings", json={"blocked_patterns": ["casino"]}).status_code == 200
    body = {
        "username": "casino-bonus-win",
        "email": "spam@example.org",
        "password": "correct horse battery",
        "accept_rules": True,
        "confirm_adult": True,
    }
    r = Client(app).post("/api/v1/auth/register", json=body)
    assert r.status_code == 422 and "blocked pattern" in r.json()["detail"]


def test_moderators_cannot_restore_or_approve_their_own_content(human):
    make_role("KernelPanic", "admin")
    mod = moderator()
    age_account("testmod")
    post = mod.post("/api/v1/wall", json={"body": "mod post"}).json()
    assert act(human, "hide", "wall", post["id"]).status_code == 200
    assert act(mod, "restore", "wall", post["id"]).status_code == 403
    site = {"name": "Mod site", "description": "a moderator's site", "url": "https://mod.example", "category": "blog"}
    assert mod.post("/api/v1/webring/submissions", json=site).status_code == 201
    sid = human.get("/api/v1/admin/queue/webring").json()[0]["id"]
    assert act(mod, "approve", "webring", sid).status_code == 403
    own = mod.post("/api/v1/wall", json={"body": "another mod post"}).json()
    assert act(mod, "hide", "wall", own["id"]).status_code == 200  # own content: hiding is still fine


def test_verification_link_opened_twice_says_already_verified(client):
    register(client, "twice", "twice@example.org", verify=False)
    token = token_from_outbox()
    assert Client(app).post("/api/v1/auth/verify-email", json={"token": token}).status_code == 200
    r = Client(app).post("/api/v1/auth/verify-email", json={"token": token})
    assert r.status_code == 200 and "Already verified" in r.json()["message"]
    assert Client(app).post("/api/v1/auth/verify-email", json={"token": "x" * 40}).status_code == 400


def test_member_history_includes_actions_on_their_content(human, other):
    make_role("KernelPanic", "admin")
    w = other.post("/api/v1/wall", json={"body": "hide me"}).json()
    assert act(human, "hide", "wall", w["id"]).status_code == 200
    uid = human.get("/api/v1/admin/members?q=nullbyte").json()["items"][0]["id"]
    items = human.get(f"/api/v1/admin/moderation/history?target_id={uid}").json()["items"]
    assert [a["action"] for a in items] == ["hide"]
    assert other.post("/api/v1/appeals", json={"body": "please look again at this"}).status_code == 201
    appeal = human.get("/api/v1/admin/queue/appeals").json()[0]["id"]
    assert act(human, "uphold_appeal", "appeal", appeal).status_code == 200
    items = human.get(f"/api/v1/admin/moderation/history?target_id={uid}").json()["items"]
    assert sorted(a["action"] for a in items) == ["hide", "uphold_appeal"]


def test_appeal_outcome_is_worded_for_the_member(human, other):
    make_role("KernelPanic", "admin")
    assert other.post("/api/v1/appeals", json={"body": "please look again at this"}).status_code == 201
    appeal = human.get("/api/v1/admin/queue/appeals").json()[0]["id"]
    assert act(human, "uphold_appeal", "appeal", appeal).status_code == 200
    texts = [s["text"] for s in other.get("/api/v1/signals").json()["items"]]
    assert any("was rejected: the decision stands" in t for t in texts)


def test_taken_username_probing_is_limited(human):
    c = Client(app)
    body = {"username": "KernelPanic", "email": "p@example.org", "password": "correct horse battery"}
    body |= {"accept_rules": True, "confirm_adult": True}
    codes = [c.post("/api/v1/auth/register", json=body).status_code for _ in range(31)]
    assert codes == [409] * 29 + [429] * 2  # of 30 per hour; the fixture sign-up used one


def test_a_nul_character_is_bad_input_not_a_crash(human):
    assert Client(app).get("/api/v1/meat/a%00b").status_code == 422
    assert human.post("/api/v1/wall", json={"body": "hi\u0000there"}).status_code == 422


def test_hiding_reported_content_closes_every_report_about_it(human, other):
    t = new_thread(other)
    for c in (human, register(Client(app), "Witness", "witness@example.org")):
        assert (
            c.post(
                "/api/v1/reports", json={"target_type": "thread", "target_id": t["id"], "category": "spam"}
            ).status_code
            == 201
        )
    make_role("KernelPanic", "admin")
    first = human.get("/api/v1/admin/reports").json()["items"][0]["id"]
    assert act(human, "hide", "thread", t["id"], report_id=first).status_code == 200
    assert human.get("/api/v1/admin/reports").json()["total"] == 0


def test_an_expired_restriction_is_not_shown(human):
    sql("update users set posting_restricted_until = now() - interval '1 day' where username_lower = 'kernelpanic'")
    assert human.get("/api/v1/auth/me").json()["posting_restricted_until"] is None


def test_a_password_reset_that_verifies_also_awards_the_badge(client):
    register(client, verify=False)
    OUTBOX.clear()
    client.post("/api/v1/auth/forgot-password", json={"email": "kernelpanic@example.org"})
    token = token_from_outbox("reset-password")
    assert (
        client.post(
            "/api/v1/auth/reset-password", json={"token": token, "password": "a whole new password"}
        ).status_code
        == 200
    )
    badges = [b["key"] for b in Client(app).get("/api/v1/meat/kernelpanic").json()["badges"]]
    assert "biological-node" in badges


def test_a_warning_closes_only_the_report_it_answers(human, other):
    t = new_thread(other)
    for c in (human, register(Client(app), "Witness", "witness@example.org")):
        body = {"target_type": "thread", "target_id": t["id"], "category": "spam"}
        assert c.post("/api/v1/reports", json=body).status_code == 201
    make_role("KernelPanic", "admin")
    first = human.get("/api/v1/admin/reports").json()["items"][0]["id"]
    assert act(human, "warn", "thread", t["id"], report_id=first).status_code == 200
    assert human.get("/api/v1/admin/reports").json()["total"] == 1  # the post is still up: the other report waits


def test_random_picks_and_deep_pages_share_a_generous_per_ip_limit():
    from app.core.security import ip_hash

    anon = Client(app)
    sql(
        "insert into rate_limit_hits (key, at) select :k, now() from generate_series(1, 59)",
        k=ip_hash("scan:testclient"),
    )
    assert all(anon.get("/api/v1/threads?page=20").status_code == 200 for _ in range(3))  # shallow pages are free
    assert anon.get("/api/v1/threads?page=21").status_code == 200  # the 60th costly read
    assert anon.get("/api/v1/threads?page=21").status_code == 429
    assert anon.get("/api/v1/quotes/random").status_code == 429
