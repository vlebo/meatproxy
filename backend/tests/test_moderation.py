import uuid

from sqlalchemy import text

from app.core.db import SessionLocal
from tests.conftest import Client, act, app, make_role, moderator, new_thread, register


def test_members_cannot_moderate(human, other):
    t = new_thread(human, "Hello", "hi", "meta")
    assert act(other, "hide", "thread", t["id"], reason="x").status_code == 403
    assert other.get("/api/v1/admin/reports").status_code == 403
    assert Client(app).get("/api/v1/admin/overview").status_code == 401


def test_report_and_resolve(human, other):
    t = new_thread(human, "Hello", "hi", "meta")
    assert (
        other.post(
            "/api/v1/reports",
            json={"target_type": "thread", "target_id": t["id"], "category": "spam", "note": "buy pills"},
        ).status_code
        == 201
    )
    assert (
        other.post(
            "/api/v1/reports", json={"target_type": "thread", "target_id": str(uuid.uuid4()), "category": "spam"}
        ).status_code
        == 404
    )
    make_role("nullbyte", "moderator")
    reports = other.get("/api/v1/admin/reports").json()["items"]
    assert len(reports) == 1 and reports[0]["target"]["title"] == "Hello"
    r = other.post(
        "/api/v1/admin/moderation/actions",
        json={"action": "hide", "target_type": "thread", "target_id": t["id"], "report_id": reports[0]["id"]},
    )
    assert r.status_code == 422  # reason required
    other.post(
        "/api/v1/admin/moderation/actions",
        json={
            "action": "hide",
            "target_type": "thread",
            "target_id": t["id"],
            "report_id": reports[0]["id"],
            "reason": "spam",
        },
    )
    assert other.get("/api/v1/admin/reports").json()["total"] == 0
    hist = other.get("/api/v1/admin/moderation/history").json()["items"]
    assert hist[0]["action"] == "hide" and hist[0]["reason"] == "spam"
    assert "hidden" in human.get("/api/v1/signals").json()["items"][0]["text"]


def test_lock_blocks_replies(human, other):
    t = new_thread(human, "Hello", "hi", "meta")
    make_role("KernelPanic", "moderator")
    act(human, "lock", "thread", t["id"], reason="done")
    assert other.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "late"}).status_code == 409


def test_restrict_and_suspend(human, other):
    make_role("KernelPanic", "moderator")
    profile_id = human.get("/api/v1/admin/members?q=nullbyte").json()["items"][0]["id"]
    act(human, "restrict", "profile", profile_id, days=2, reason="cool off")
    assert other.post("/api/v1/wall", json={"body": "hi"}).status_code == 403
    act(human, "suspend", "profile", profile_id, reason="abuse")
    assert not other.get("/api/v1/auth/me").json()["authenticated"]
    assert (
        Client(app)
        .post("/api/v1/auth/login", json={"identifier": "nullbyte", "password": "correct horse battery"})
        .status_code
        == 403
    )


def test_moderator_cannot_act_on_admin(human, other):
    make_role("KernelPanic", "admin")
    make_role("nullbyte", "moderator")
    admin_id = other.get("/api/v1/admin/members?q=kernel").json()["items"][0]["id"]
    assert act(other, "suspend", "profile", admin_id, reason="coup").status_code == 403


def test_appeal_flow(human, other):
    make_role("KernelPanic", "admin")
    assert other.post("/api/v1/appeals", json={"body": "I was only joking about DNS."}).status_code == 201
    assert other.post("/api/v1/appeals", json={"body": "Second appeal attempt"}).status_code == 409
    a = human.get("/api/v1/admin/queue/appeals").json()[0]
    act(human, "overturn_appeal", "appeal", a["id"], reason="fair")
    assert other.get("/api/v1/me/appeals").json()[0]["status"] == "overturned"


def test_webring_approval_and_safe_redirects(human):
    r = human.post(
        "/api/v1/webring/submissions",
        json={
            "name": "My Site",
            "description": "A personal homepage",
            "url": "https://example.org/",
            "category": "blog",
        },
    )
    assert r.status_code == 201
    assert Client(app).get("/api/v1/webring").json()["sites"] == []
    make_role("KernelPanic", "admin")
    q = human.get("/api/v1/admin/queue/webring").json()
    act(human, "approve", "webring", q[0]["id"])
    assert len(Client(app).get("/api/v1/webring").json()["sites"]) == 1
    go = Client(app).get("/api/v1/webring/go?direction=next&site=https://evil.example", follow_redirects=False)
    assert go.status_code == 302 and go.headers["location"] == "https://example.org/"
    assert "independent-web" in [b["key"] for b in Client(app).get("/api/v1/meat/kernelpanic").json()["badges"]]
    # Listed sites carry an id, so the public Report button can target them.
    site_id = Client(app).get("/api/v1/webring").json()["sites"][0]["id"]
    r = human.post("/api/v1/reports", json={"target_type": "webring", "target_id": site_id, "category": "spam"})
    assert r.status_code == 201
    assert human.get("/api/v1/admin/reports").json()["items"][0]["target"]["title"] == "My Site"


def test_archive_submission_approval(human):
    human.post(
        "/api/v1/archive/submissions",
        json={
            "title": "Under construction GIFs",
            "description": "A beloved genre of web art.",
            "category": "internet-archaeology",
        },
    )
    assert Client(app).get("/api/v1/archive").json()["total"] == 0
    make_role("KernelPanic", "admin")  # moderators may not approve their own submissions; admins may
    q = human.get("/api/v1/admin/queue/archive").json()
    act(human, "approve", "archive", q[0]["id"])
    assert Client(app).get("/api/v1/archive/random").json()["title"] == "Under construction GIFs"


def test_admin_settings(human):
    make_role("KernelPanic", "admin")
    assert human.patch("/api/v1/admin/settings", json={"registration_enabled": "yes"}).status_code == 422
    assert human.patch("/api/v1/admin/settings", json={"smtp_password": "x"}).status_code == 422
    human.patch("/api/v1/admin/settings", json={"registration_enabled": False})
    r = Client(app).post(
        "/api/v1/auth/register",
        json={
            "username": "late",
            "email": "l@example.org",
            "password": "correct horse battery",
            "accept_rules": True,
            "confirm_adult": True,
        },
    )
    assert r.status_code == 403
    assert human.get("/api/v1/admin/audit").json()["items"][0]["event"] == "settings_changed"


def test_blocked_patterns(human):
    make_role("KernelPanic", "admin")
    human.patch("/api/v1/admin/settings", json={"blocked_patterns": ["crypto\\s*giveaway"]})
    register(Client(app), "poster", "p@example.org")
    assert human.post("/api/v1/wall", json={"body": "free CRYPTO giveaway"}).status_code == 422


def test_blocked_patterns_validated(human):
    make_role("KernelPanic", "admin")

    def save(patterns):
        return human.patch("/api/v1/admin/settings", json={"blocked_patterns": patterns}).status_code

    assert save(["(unclosed"]) == 422
    assert save(["x" * 201]) == 422 and save([""]) == 422 and save([3]) == 422
    assert save([f"word{i}" for i in range(51)]) == 422
    assert save(["crypto\\s*giveaway", "(free|cheap) pills", "a+b*"]) == 200


def test_rss(human):
    human.post("/api/v1/threads", json={"channel": "meta", "title": "Feed <me>", "body": "x"})
    r = Client(app).get("/api/v1/feeds/meatspace.xml")
    assert r.status_code == 200 and "Feed &lt;me&gt;" in r.text
    assert Client(app).get("/api/v1/feeds/daily.xml").status_code == 200


def test_report_profile_by_username(human, other):
    assert (
        other.post(
            "/api/v1/reports", json={"target_type": "profile", "target_id": "KernelPanic", "category": "impersonation"}
        ).status_code
        == 201
    )
    assert (
        other.post(
            "/api/v1/reports", json={"target_type": "profile", "target_id": "nobody-here", "category": "spam"}
        ).status_code
        == 404
    )


def test_wall_feed_shows_former_human_for_deleted_accounts(human):
    human.post("/api/v1/wall", json={"body": "last words"})
    human.request("DELETE", "/api/v1/me/account", json={"password": "correct horse battery"})
    with SessionLocal() as db:  # account deletion hides own wall posts; restore one to see how the feed names it
        db.execute(text("update wall_posts set visibility='visible'"))
        db.commit()
    xml = Client(app).get("/api/v1/feeds/wall.xml").text
    assert "from Former Human" in xml and "deleted_" not in xml


def test_account_deletion_clears_report_notes(human, other):
    t = new_thread(human)
    report = {"target_type": "thread", "target_id": t["id"], "category": "spam", "note": "he lives at 12 Elm St"}
    assert other.post("/api/v1/reports", json=report).status_code == 201
    assert other.request("DELETE", "/api/v1/me/account", json={"password": "correct horse battery"}).status_code == 200
    with SessionLocal() as db:  # the report stays for moderation history, the reporter's words go
        assert db.execute(text("select note from reports")).scalars().all() == [None]


def test_quotes_are_preapproved_reactable_and_moderated(human, other):
    body = "<manager> Can we replace DevOps with AI?\n<sysadmin> Who gives it production access?"
    r = human.post("/api/v1/quotes/submissions", json={"body": body, "context": "#ops", "credit_submitter": True})
    assert r.status_code == 201
    assert Client(app).get("/api/v1/quotes").json()["total"] == 0  # nothing public before review
    make_role("KernelPanic", "admin")
    q = human.get("/api/v1/admin/queue/quotes").json()
    assert q[0]["body"] == body
    act(human, "approve", "quote", q[0]["id"])
    page = Client(app).get("/api/v1/quotes").json()
    assert page["total"] == 1 and page["items"][0]["contributor"]["username"] == "KernelPanic"
    n = page["items"][0]["number"]
    assert Client(app).get("/api/v1/quotes/random").json()["number"] == n
    assert "MEATQUOTE #" in Client(app).get("/api/v1/feeds/quotes.xml").text
    react = {"target_type": "quote", "target_id": q[0]["id"], "kind": "relatable"}
    assert other.post("/api/v1/reactions", json=react).status_code == 201
    assert Client(app).get(f"/api/v1/quotes/{n}").json()["reactions"]["counts"] == {"relatable": 1}
    assert human.get("/api/v1/me/export").json()["quotes_submitted"][0]["status"] == "approved"
    # Hidden quotes vanish and can no longer be reacted to.
    act(human, "hide", "quote", q[0]["id"], reason="names")
    assert Client(app).get(f"/api/v1/quotes/{n}").status_code == 404
    assert other.post("/api/v1/reactions", json={**react, "kind": "needs-coffee"}).status_code == 404


def test_suggestions_feature_is_gone(human):
    make_role("KernelPanic", "moderator")
    assert human.get("/api/v1/admin/queue/suggestions").status_code == 422
    assert human.get("/api/v1/admin/queue/quotes").status_code == 200
    assert "suggestions" not in human.get("/api/v1/admin/overview").json()["queues"]
    assert human.post("/api/v1/suggestions", json={"kind": "translation", "body": "synergy"}).status_code in (404, 405)


def test_reports_about_staff_are_closed_by_administrators(human, other):
    make_role("KernelPanic", "moderator")
    own = human.post("/api/v1/threads", json={"channel": "meta", "title": "Mine", "body": "x"}).json()
    other_thread = other.post("/api/v1/threads", json={"channel": "meta", "title": "Theirs", "body": "y"}).json()
    for t in (own, other_thread):
        report = {"target_type": "thread", "target_id": t["id"], "category": "spam"}
        assert other.post("/api/v1/reports", json=report).status_code == 201
    reps = {r["target_id"]: r["id"] for r in human.get("/api/v1/admin/reports").json()["items"]}

    def act(action, target_type, target_id, **kw):
        body = {"action": action, "target_type": target_type, "target_id": target_id, **kw}
        return human.post("/api/v1/admin/moderation/actions", json=body)

    assert act("dismiss_report", "report", reps[own["id"]]).status_code == 403  # a report about yourself
    # Nor through the back door: attaching that report to some other action.
    assert act("pin", "thread", other_thread["id"], report_id=reps[own["id"]]).status_code == 422
    assert act("dismiss_report", "report", reps[other_thread["id"]]).status_code == 200  # a member's: fine
    make_role("KernelPanic", "admin")
    assert act("dismiss_report", "report", reps[own["id"]]).status_code == 200


def test_a_report_about_yourself_stays_open_when_you_act_on_the_content(human, other):
    make_role("KernelPanic", "moderator")
    own = human.post("/api/v1/threads", json={"channel": "meta", "title": "Mine", "body": "x"}).json()
    report = {"target_type": "thread", "target_id": own["id"], "category": "spam"}
    assert other.post("/api/v1/reports", json=report).status_code == 201
    rep = human.get("/api/v1/admin/reports").json()["items"][0]["id"]
    body = {
        "action": "move",
        "target_type": "thread",
        "target_id": own["id"],
        "channel": "meta",
        "report_id": rep,
        "reason": "tidy",
    }
    assert human.post("/api/v1/admin/moderation/actions", json=body).status_code == 200  # moving your own: allowed
    assert [r["id"] for r in human.get("/api/v1/admin/reports").json()["items"]] == [rep]  # still open


def test_per_hour_limits_cannot_be_zero(human):
    make_role("KernelPanic", "admin")
    assert human.patch("/api/v1/admin/settings", json={"wall_posts_per_hour": 0}).status_code == 422
    assert human.patch("/api/v1/admin/settings", json={"wall_posts_per_hour": 1}).status_code == 200


def test_two_admins_cannot_demote_each_other_at_once(human, other, monkeypatch):
    import app.api.v1.admin as admin_api

    make_role("KernelPanic", "admin")
    make_role("nullbyte", "admin")
    real_lock = admin_api.xact_lock

    def other_admin_wins_first(db, key):  # nullbyte's demotion of KernelPanic commits while this request runs
        with SessionLocal.begin() as s:
            s.execute(text("update users set role = 'member' where username = 'KernelPanic'"))
        real_lock(db, key)

    monkeypatch.setattr(admin_api, "xact_lock", other_admin_wins_first)
    with SessionLocal() as db:
        uid = db.execute(text("select id from users where username = 'nullbyte'")).scalar()
    assert human.put(f"/api/v1/admin/members/{uid}/role", json={"role": "member"}).status_code == 403
    with SessionLocal() as db:
        assert db.execute(text("select count(*) from users where role = 'admin'")).scalar() == 1


def test_appeals_are_decided_once_and_never_by_the_appellant(human, other):

    make_role("KernelPanic", "admin")
    make_role("nullbyte", "admin")
    assert other.post("/api/v1/appeals", json={"body": "I was only joking about DNS."}).status_code == 201
    a = human.get("/api/v1/admin/queue/appeals").json()[0]
    assert act(other, "overturn_appeal", "appeal", a["id"]).status_code == 403  # their own appeal
    assert act(human, "uphold_appeal", "appeal", a["id"]).status_code == 200
    assert act(human, "overturn_appeal", "appeal", a["id"]).status_code == 409  # already decided


def test_a_restored_guestbook_entry_goes_back_to_hidden(human, other):
    import time

    sign = {"name": "x", "message": "hello neighbour", "form_ts": int(time.time() * 1000) - 5000}
    e = other.post("/api/v1/meat/kernelpanic/guestbook", json=sign).json()
    mod = register(Client(app), "Gatekeeper", "keeper@example.org")
    make_role("Gatekeeper", "moderator")
    assert act(mod, "hide", "guestbook", e["id"]).status_code == 200
    assert act(mod, "restore", "guestbook", e["id"]).status_code == 200
    assert Client(app).get("/api/v1/meat/kernelpanic/guestbook").json()["total"] == 0  # not public
    assert human.get("/api/v1/meat/kernelpanic/guestbook").json()["items"][0]["status"] == "hidden"


def test_the_only_admin_cannot_delete_their_account(human, other):
    make_role("KernelPanic", "admin")
    gone = {"password": "correct horse battery"}
    assert human.request("DELETE", "/api/v1/me/account", json=gone).status_code == 409
    make_role("nullbyte", "admin")
    assert human.request("DELETE", "/api/v1/me/account", json=gone).status_code == 200
    with SessionLocal() as db:
        assert db.execute(text("select role from users where status = 'deleted'")).scalar() == "member"


def test_guestbook_badge_waits_for_approval(human, other):
    import time

    make_role("KernelPanic", "admin")
    assert human.patch("/api/v1/admin/settings", json={"members_guestbook_premoderated": True}).status_code == 200
    sign = {"name": "x", "message": "please approve me", "form_ts": int(time.time() * 1000) - 5000}
    assert other.post("/api/v1/guestbook", json=sign).json()["status"] == "pending"

    def badges():
        return [b["key"] for b in Client(app).get("/api/v1/meat/nullbyte").json()["badges"]]

    assert "evidence-of-existence" not in badges()
    entry = human.get("/api/v1/admin/queue/guestbook").json()[0]
    assert act(human, "approve", "guestbook", entry["id"]).status_code == 200
    assert "evidence-of-existence" in badges()


def test_a_deleted_wall_reply_takes_its_notice_along(human, other):
    post = human.post("/api/v1/wall", json={"body": "anyone up?"}).json()
    r = other.post(f"/api/v1/wall/{post['number']}/replies", json={"body": "me"}).json()
    assert human.get("/api/v1/signals").json()["total"] == 1
    assert other.delete(f"/api/v1/wall/{r['number']}").status_code == 200
    assert human.get("/api/v1/signals").json()["total"] == 0


def test_a_restored_site_guestbook_entry_is_public_again(human):
    import time

    sign = {"name": "x", "message": "site guestbook hello", "form_ts": int(time.time() * 1000) - 5000}
    e = human.post("/api/v1/guestbook", json=sign).json()
    mod = register(Client(app), "Gatekeeper", "keeper@example.org")
    make_role("Gatekeeper", "moderator")
    assert act(mod, "hide", "guestbook", e["id"]).status_code == 200
    assert Client(app).get("/api/v1/guestbook").json()["total"] == 0
    assert act(mod, "restore", "guestbook", e["id"]).status_code == 200
    assert Client(app).get("/api/v1/guestbook").json()["total"] == 1  # no owner who could unhide it


def test_moderators_cannot_read_appeals(human):
    assert human.post("/api/v1/appeals", json={"body": "I was only joking about DNS."}).status_code == 201
    assert moderator().get("/api/v1/admin/queue/appeals").status_code == 403


ADMIN_ONLY = {
    ("PUT", "/api/v1/admin/members/{user_id}/role"),
    ("GET", "/api/v1/admin/channels"),
    ("PUT", "/api/v1/admin/channels"),
    ("GET", "/api/v1/admin/daily-questions"),
    ("POST", "/api/v1/admin/daily-questions"),
    ("GET", "/api/v1/admin/settings"),
    ("PATCH", "/api/v1/admin/settings"),
    ("GET", "/api/v1/admin/audit"),
}


def test_admin_only_routes_refuse_everyone_else(other):
    from fastapi.routing import APIRoute

    from app.api.v1.admin import router
    from app.auth.deps import admin

    def needs_admin(dependant):
        return any(d.call is admin or needs_admin(d) for d in dependant.dependencies)

    found = {
        (m, "/api/v1" + r.path)
        for r in router.routes
        if isinstance(r, APIRoute) and needs_admin(r.dependant)
        for m in r.methods
    }
    assert found == ADMIN_ONLY  # a route that lost (or gained) Depends(admin) shows up here
    mod = moderator()
    for method, path in sorted(ADMIN_ONLY):
        url = path.replace("{user_id}", str(uuid.uuid4()))
        body = {"json": {}} if method != "GET" else {}
        assert Client(app).request(method, url, **body).status_code == 401, url
        assert other.request(method, url, **body).status_code == 403, url
        assert mod.request(method, url, **body).status_code == 403, url


def test_admin_changes_roles_channels_questions_and_reads_settings(human, other):
    make_role("KernelPanic", "admin")
    with SessionLocal() as db:
        uid = db.scalar(text("select id from users where username_lower = 'nullbyte'"))
    assert human.put(f"/api/v1/admin/members/{uid}/role", json={"role": "moderator"}).json() == {"role": "moderator"}
    assert other.get("/api/v1/auth/me").json()["role"] == "moderator"
    assert human.put(f"/api/v1/admin/members/{uuid.uuid4()}/role", json={"role": "admin"}).status_code == 404
    events = human.get("/api/v1/admin/audit").json()["items"]
    assert events[0]["event"] == "role_changed"
    assert events[0]["details"] == {"user_id": str(uid), "old": "member", "new": "moderator"}

    ch = {"slug": "new-channel", "name": "New channel", "description": "fresh", "position": 5, "enabled": False}
    assert human.put("/api/v1/admin/channels", json=ch).status_code == 200
    assert ch in human.get("/api/v1/admin/channels").json()
    assert human.put("/api/v1/admin/channels", json={**ch, "name": "Renamed"}).status_code == 200
    assert {**ch, "name": "Renamed"} in human.get("/api/v1/admin/channels").json()

    q = {"text": "What did DNS break today?", "scheduled_for": "2031-01-01"}
    assert human.post("/api/v1/admin/daily-questions", json=q).status_code == 201
    listed = human.get("/api/v1/admin/daily-questions").json()
    assert any(x["text"] == q["text"] and x["scheduled_for"] == q["scheduled_for"] for x in listed)
    assert human.post("/api/v1/admin/daily-questions", json=q).status_code == 409  # same day
    assert human.post("/api/v1/admin/daily-questions", json={"text": q["text"]}).status_code == 409  # same text

    assert human.get("/api/v1/admin/settings").json()["registration_enabled"] is True
