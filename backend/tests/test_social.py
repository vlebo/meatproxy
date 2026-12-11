import time

from sqlalchemy import text

from app.core.db import SessionLocal
from tests.conftest import Client, act, age_account, app, make_role, new_thread, register, sql


def gb(c, **kw):
    body = {
        "name": "Some Random Human",
        "message": "I miss when websites had guestbooks.",
        "form_ts": int(time.time() * 1000) - 5000,
        **kw,
    }
    return c.post("/api/v1/guestbook", json=body)


def test_anonymous_guestbook_is_premoderated(human):
    client = Client(app)
    r = gb(client)
    assert r.status_code == 201 and r.json()["status"] == "pending"
    assert client.get("/api/v1/guestbook").json()["total"] == 0
    make_role("KernelPanic", "moderator")
    q = human.get("/api/v1/admin/queue/guestbook").json()
    assert len(q) == 1
    act(human, "approve", "guestbook", q[0]["id"])
    assert client.get("/api/v1/guestbook").json()["total"] == 1


def test_guestbook_spam_controls(client):
    assert gb(client, homepage_url="http://bot").status_code == 422  # honeypot
    assert gb(client, form_ts=int(time.time() * 1000)).status_code == 422  # too fast
    assert gb(client, message="a https://a.b https://c.d").status_code == 422  # link limit
    assert gb(client).status_code == 201
    assert gb(client).status_code == 409  # duplicate
    assert gb(client, message="  I miss when websites had guestbooks.\n").status_code == 409  # padding doesn't bypass


def test_verified_member_guestbook_immediate(human):
    assert gb(human).json()["status"] == "approved"


def test_personal_guestbook(human, other):
    r = other.post(
        "/api/v1/meat/kernelpanic/guestbook",
        json={"name": "x", "message": "hello neighbour", "form_ts": int(time.time() * 1000) - 5000},
    )
    assert r.status_code == 201
    anon = Client(app)
    assert (
        anon.post(
            "/api/v1/meat/kernelpanic/guestbook", json={"name": "x", "message": "anon hi", "form_ts": 1}
        ).status_code
        == 401
    )
    human.patch(f"/api/v1/me/guestbook/{r.json()['id']}", json={"hidden": True})
    assert anon.get("/api/v1/meat/kernelpanic/guestbook").json()["total"] == 0
    human.patch("/api/v1/me/preferences", json={"guestbook_mode": "off"})
    assert (
        other.post(
            "/api/v1/meat/kernelpanic/guestbook",
            json={"name": "x", "message": "again", "form_ts": int(time.time() * 1000) - 5000},
        ).status_code
        == 403
    )


def test_daily_checkin_and_private_exclusion(human, other):
    d = Client(app).get("/api/v1/daily").json()
    assert d["question"]["text"] and d["statistics"]["operational"] == 0
    human.put("/api/v1/daily/checkin", json={"status": "degraded"})
    human.put("/api/v1/daily/checkin", json={"status": "operational"})  # update same day
    other.put("/api/v1/daily/checkin", json={"status": "degraded", "public": False})
    stats = Client(app).get("/api/v1/daily/statistics").json()["statistics"]
    assert stats["operational"] == 1 and stats["degraded"] == 0
    assert human.put("/api/v1/daily/checkin", json={"status": "dead"}).status_code == 422
    human.put("/api/v1/daily/response", json={"body": "Opened a jar."})
    human.put("/api/v1/daily/response", json={"body": "Opened two jars."})
    resp = Client(app).get("/api/v1/daily").json()["responses"]
    assert resp["total"] == 1 and resp["items"][0]["body"] == "Opened two jars."


def test_manifesto_sign_unsign(human):
    assert Client(app).get("/api/v1/manifesto/statistics").json()["signatories"] == 0
    assert human.post("/api/v1/manifesto/sign").json() == {"signatories": 1, "signed": True}
    human.post("/api/v1/manifesto/sign")
    assert human.delete("/api/v1/manifesto/sign").json() == {"signatories": 0, "signed": False}


def test_network_stats_are_real(client):
    s = client.get("/api/v1/network/statistics").json()
    assert s == {
        "registered_humans": 0,
        "public_transmissions": 0,
        "threads": 0,
        "guestbook_entries": 0,
        "operational_humans": 0,
    }


def test_profile_privacy(human, other):
    human.patch("/api/v1/me/profile", json={"bio": "Fixes DNS", "human_class": "Legacy Human"})
    pub = Client(app).get("/api/v1/meat/KernelPanic").json()
    assert "email" not in pub and pub["bio"] == "Fixes DNS" and "last_active_at" not in pub
    assert "legacy-human" in [b["key"] for b in pub["badges"]]
    assert {c["username"] for c in Client(app).get("/api/v1/meat").json()["items"]} == {"KernelPanic", "nullbyte"}
    human.patch("/api/v1/me/preferences", json={"in_directory": False, "show_activity": False})
    assert [c["username"] for c in Client(app).get("/api/v1/meat").json()["items"]] == ["nullbyte"]
    human.post("/api/v1/wall", json={"body": "secret-ish"})
    assert Client(app).get("/api/v1/wall?author=kernelpanic").json()["total"] == 0


def test_new_profiles_ask_before_search_indexing(human):
    prefs = human.get("/api/v1/me/preferences").json()
    assert prefs["indexable"] is False and prefs["in_directory"] is True and prefs["show_activity"] is True
    human.patch("/api/v1/me/preferences", json={"indexable": True, "in_directory": False, "show_activity": False})
    prefs = human.get("/api/v1/me/preferences").json()
    assert prefs["indexable"] is True and prefs["in_directory"] is False and prefs["show_activity"] is False


def test_profile_mass_assignment_rejected(human):
    assert human.patch("/api/v1/me/profile", json={"role": "admin"}).status_code == 422
    assert human.patch("/api/v1/me/profile", json={"website": "javascript:alert(1)"}).status_code == 422
    assert human.patch("/api/v1/me/profile", json={"avatar": {"evil": 1}}).status_code == 422
    assert human.get("/api/v1/auth/me").json()["role"] == "member"


def test_export_and_delete_account(human, other):
    human.put("/api/v1/me/favourites/nullbyte")
    other.put("/api/v1/me/favourites/kernelpanic")
    site = {"name": "Kernel Panic Blog", "description": "Mostly DNS.", "url": "https://kp.example", "category": "blog"}
    assert human.post("/api/v1/webring/submissions", json=site).status_code == 201
    art = {"title": "A fine artifact", "description": "Found on a forum.", "category": "human-errors"}
    assert human.post("/api/v1/archive/submissions", json={**art, "commentary": "my own words"}).status_code == 201
    quote = {"body": "<a> it works on my machine\n<b> then we ship your machine"}
    assert human.post("/api/v1/quotes/submissions", json=quote).status_code == 201
    ts = int(time.time() * 1000) - 5000
    for msg in ("kind words", "abuse"):
        sign = {"name": "x", "message": msg, "form_ts": ts}
        assert other.post("/api/v1/meat/kernelpanic/guestbook", json=sign).status_code == 201
    sql(
        "update guestbook_entries set status = 'rejected' where message = 'abuse'"
    )  # a moderator removed the abusive one
    human.post("/api/v1/threads", json={"channel": "meta", "title": "My thread", "body": "content"})
    human.post("/api/v1/wall", json={"body": "my transmission"})
    data = human.get("/api/v1/me/export").json()
    assert data["account"]["email"] == "kernelpanic@example.org" and len(data["threads"]) == 1
    assert "null@example.org" not in str(data)
    assert data["webring_sites"][0]["url"] == "https://kp.example/" and len(data["archive_submissions"]) == 1
    assert data["archive_submissions"][0]["commentary"] == "my own words"
    assert data["account"]["status"] == "active" and data["sessions"][0]["user_agent"] is not None
    assert [g["message"] for g in data["guestbook_entries_received"]] == ["kind words"]
    assert other.get("/api/v1/me/export").json()["guestbook_entries_written"][0]["name"] == "nullbyte"
    assert human.request("DELETE", "/api/v1/me/account", json={"password": "wrong"}).status_code == 403
    sql(
        "update archive_entries set status = 'approved'"
    )  # the archive entry was approved; the quote is still waiting for review
    assert human.request("DELETE", "/api/v1/me/account", json={"password": "correct horse battery"}).status_code == 200
    assert Client(app).get("/api/v1/meat/kernelpanic").status_code == 404
    with SessionLocal() as db:  # the pending quote went with the account, so no moderator can publish it later
        assert db.execute(text("select count(*) from quotes")).scalar() == 0
        gone = "select last_active_at from users where status = 'deleted'"
        assert db.execute(text(gone)).scalar() is None
    t = Client(app).get("/api/v1/threads").json()["items"][0]
    assert t["author"]["display_name"] == "Former Human" and t["author"]["username"] is None
    assert Client(app).get("/api/v1/wall").json()["total"] == 0
    with SessionLocal() as db:
        assert db.execute(text("select count(*) from users where email is not null")).scalar() == 1
        assert db.execute(text("select count(*) from favourite_humans")).scalar() == 0
        assert db.execute(text("select count(*) from webring_sites")).scalar() == 0
        assert db.execute(text("select count(*) from archive_entries")).scalar() == 1  # approved: kept, as Former Human
    # Username is free again.
    register(Client(app), "KernelPanic", "kp2@example.org")


def test_daily_question_stays_put_once_answered(human):
    asked = human.get("/api/v1/daily").json()["question"]["text"]
    assert human.put("/api/v1/daily/response", json={"body": "Meatspace."}).status_code == 200
    sql("insert into daily_questions (text, active) values ('A brand new question?', true)")
    assert human.get("/api/v1/daily").json()["question"]["text"] == asked


def test_daily_history_does_not_change_when_questions_are_added(human):
    with SessionLocal.begin() as db:  # one answer, three days ago
        db.execute(
            text(
                "insert into daily_responses (id, user_id, day, question_id, body, visibility, created_at)"
                " select gen_random_uuid(), u.id, (now() at time zone 'utc')::date - 3,"
                " (select min(id) from daily_questions), 'Yes.',"
                " 'visible', now() from users u where u.username = 'KernelPanic'"
            )
        )
    before = human.get("/api/v1/daily/history?days=30").json()
    feed = human.get("/api/v1/feeds/daily.xml").text
    assert [h["responses"] for h in before] == [1]  # days nobody answered are left out
    sql("insert into daily_questions (text, active) values ('A brand new question?', true)")
    assert human.get("/api/v1/daily/history?days=30").json() == before
    assert human.get("/api/v1/feeds/daily.xml").text.count("<item>") == feed.count("<item>") == 2  # today + that day


def test_daily_history_query_count_is_constant(client):
    from sqlalchemy import event

    from app.core.db import engine

    queries = []
    listener = lambda *a, **k: queries.append(1)  # noqa: E731
    event.listen(engine, "before_cursor_execute", listener)
    try:
        assert client.get("/api/v1/daily/history?days=365").status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", listener)
    assert len(queries) < 10


def test_unverified_profile_is_private_and_restricted_users_cannot_edit_profile(client, other):
    register(client, verify=False)
    client.patch("/api/v1/me/profile", json={"bio": "buy pills", "website": "https://spam.example"})
    assert Client(app).get("/api/v1/meat/KernelPanic").status_code == 404
    assert client.get("/api/v1/meat/KernelPanic").status_code == 200  # the owner still sees it
    make_role("KernelPanic", "admin")
    other_id = client.get("/api/v1/admin/members?q=nullbyte").json()["items"][0]["id"]
    act = {"action": "restrict", "target_type": "profile", "target_id": other_id, "reason": "spam", "days": 1}
    assert client.post("/api/v1/admin/moderation/actions", json=act).status_code == 200
    assert other.patch("/api/v1/me/profile", json={"bio": "still spam"}).status_code == 403


def test_settings_password_checks_are_rate_limited(human):
    wrong = {"current_password": "wrong", "new_password": "x" * 12}
    for _ in range(10):
        assert human.post("/api/v1/me/password", json=wrong).status_code == 403
    assert human.post("/api/v1/me/email", json={"email": "new@example.org", "password": "wrong"}).status_code == 429


def test_wall_post_counts_every_reply(human):
    w = human.post("/api/v1/wall", json={"body": "busy"}).json()
    with SessionLocal.begin() as db:
        db.execute(
            text(
                "insert into wall_posts (id, author_id, parent_id, body, visibility, created_at)"
                " select gen_random_uuid(), author_id, id, 'me too', 'visible', now()"
                " from wall_posts, generate_series(1, 201)"
                " where id = :w"
            ),
            {"w": w["id"]},
        )
    page = human.get(f"/api/v1/wall/{w['number']}").json()
    assert (page["reply_count"], len(page["replies"])) == (201, 200)


def test_a_switched_off_guestbook_is_not_public(human, other):
    sign = {"message": "hello there", "form_ts": int(time.time() * 1000) - 5000}
    assert other.post("/api/v1/meat/kernelpanic/guestbook", json=sign).status_code == 201
    human.patch("/api/v1/me/preferences", json={"guestbook_mode": "off"})
    assert Client(app).get("/api/v1/meat/kernelpanic/guestbook").json()["total"] == 0
    assert human.get("/api/v1/meat/kernelpanic/guestbook").json()["total"] == 1  # the owner still sees it


def test_guestbook_duplicates_are_per_sender(human, other):
    ts = int(time.time() * 1000) - 5000
    sign = {"message": "Greetings from Earth", "form_ts": ts}
    assert other.post("/api/v1/meat/kernelpanic/guestbook", json=sign).status_code == 201
    assert other.post("/api/v1/meat/kernelpanic/guestbook", json=sign).status_code == 409  # same again, same book
    site = {**sign, "name": "x"}
    assert human.post("/api/v1/guestbook", json=site).status_code == 201
    assert other.post("/api/v1/guestbook", json=site).status_code == 201  # someone else may say the same
    assert other.post("/api/v1/guestbook", json=site).status_code == 409


def test_wall_replies_can_be_edited_by_their_author(human, other):
    w = human.post("/api/v1/wall", json={"body": "post"}).json()
    r = other.post(f"/api/v1/wall/{w['id']}/replies", json={"body": "typo"}).json()
    assert human.patch(f"/api/v1/wall/{r['id']}", json={"body": "not mine"}).status_code == 404
    assert other.patch(f"/api/v1/wall/{r['id']}", json={"body": "fixed"}).status_code == 200
    reply = human.get(f"/api/v1/wall/{w['number']}").json()["replies"][0]
    assert (reply["body"], reply["can_edit"]) == ("fixed", False)


def test_a_member_signs_the_guestbook_as_themselves(human):
    assert gb(human, name="SomeoneElse").json()["name"] == "KernelPanic"


def test_an_unanswered_past_day_has_no_question(human):
    import datetime as dt

    day = (dt.datetime.now(dt.UTC).date() - dt.timedelta(days=5)).isoformat()
    assert human.get(f"/api/v1/daily/history/{day}").json()["question"] is None
    assert human.get(f"/api/v1/daily/history/{dt.datetime.now(dt.UTC).date().isoformat()}").json()["question"]


def test_ipv6_visitors_are_counted_per_64_block():
    from types import SimpleNamespace

    from app.api.v1.auth import client_ip

    def ip(host):
        return client_ip(SimpleNamespace(client=SimpleNamespace(host=host)))

    assert ip("2001:db8:1:2:aaaa::1") == ip("2001:db8:1:2:bbbb::9") == "2001:db8:1:2::/64"
    assert ip("2001:db8:1:3::1") != ip("2001:db8:1:2::1")
    assert ip("203.0.113.7") == "203.0.113.7"
    assert ip("::ffff:203.0.113.7") == "203.0.113.7"  # an IPv4 visitor written as IPv6: not the shared ::/64
    assert ip("::ffff:198.51.100.1") != ip("::ffff:203.0.113.7")


def test_reactions_say_whether_anything_changed(human):
    w = human.post("/api/v1/wall", json={"body": "react to me"}).json()
    kind = next(iter(human.get("/api/v1/catalog").json()["reactions"]))
    react = {"target_type": "wall", "target_id": w["id"], "kind": kind}
    assert human.post("/api/v1/reactions", json=react).json()["changed"] is True
    assert human.post("/api/v1/reactions", json=react).json()["changed"] is False  # a second tab
    assert human.request("DELETE", "/api/v1/reactions", json=react).json()["changed"] is True
    assert human.request("DELETE", "/api/v1/reactions", json=react).json()["changed"] is False


def test_too_long_links_are_refused_not_cut(human):

    age_account("KernelPanic")  # brand-new accounts may not post links at all
    ok = "https://example.org/" + "a" * 200
    assert human.patch("/api/v1/me/profile", json={"links": [{"label": "Blog", "url": ok}]}).status_code == 200
    long = "https://example.org/" + "a" * 300
    # Profile links have no length limit of their own: only clean_url stops a long one.
    assert human.patch("/api/v1/me/profile", json={"links": [{"label": "Blog", "url": long}]}).status_code == 422


def test_home_stats_skip_closed_channels_and_replies_under_hidden_posts(human):
    before = human.get("/api/v1/network/statistics").json()
    w = human.post("/api/v1/wall", json={"body": "parent"}).json()
    human.post(f"/api/v1/wall/{w['id']}/replies", json={"body": "child"})
    human.post("/api/v1/threads", json={"channel": "production-is-down", "title": "Counted?", "body": "x"})
    with SessionLocal.begin() as db:
        db.execute(text("update wall_posts set visibility = 'hidden' where id = :i"), {"i": w["id"]})
        db.execute(text("update channels set enabled = false where slug = 'production-is-down'"))
    after = human.get("/api/v1/network/statistics").json()
    assert after["public_transmissions"] == before["public_transmissions"]
    assert after["threads"] == before["threads"]


def test_an_answer_to_a_question_that_changed_is_refused(human):
    q = Client(app).get("/api/v1/daily").json()["question"]
    wrong = {"body": "my answer", "question_id": q["id"] + 1}
    assert human.put("/api/v1/daily/response", json=wrong).status_code == 409
    assert human.put("/api/v1/daily/response", json={"body": "my answer", "question_id": q["id"]}).status_code == 200


def test_members_do_not_share_the_anonymous_ip_limit(human):
    for i in range(6):  # one more than the per-IP limit for anonymous visitors
        assert gb(human, message=f"member entry number {i}").status_code == 201


def test_deep_profile_guestbook_pages_are_empty_not_refused(human):
    assert Client(app).get("/api/v1/meat/kernelpanic/guestbook?page=501").status_code == 200


def test_a_longer_link_wait_does_not_block_other_profile_edits(human):
    age_account("KernelPanic", 2)
    link = {"links": [{"label": "Blog", "url": "https://kp.example/"}]}
    assert human.patch("/api/v1/me/profile", json=link).status_code == 200
    make_role("KernelPanic", "admin")
    assert human.patch("/api/v1/admin/settings", json={"new_account_link_days": 7}).status_code == 200
    make_role("KernelPanic", "member")
    # The form sends the saved link back with every save: that is not a new link.
    assert human.patch("/api/v1/me/profile", json={**link, "bio": "new bio"}).status_code == 200
    new = {"links": [{"label": "Other", "url": "https://other.example/"}]}
    assert human.patch("/api/v1/me/profile", json=new).status_code == 422


def test_export_lists_moderation_actions_but_not_the_moderator(human, other):
    make_role("nullbyte", "admin")
    profile_id = other.get("/api/v1/admin/members?q=kernelpanic").json()["items"][0]["id"]
    assert act(other, "warn", "profile", profile_id, reason="be nice").status_code == 200
    t = new_thread(human)
    # A staff-only note: the member is never told why a thread was locked, and it may name other people.
    assert act(other, "lock", "thread", t["id"], reason="nullbyte and spammer42 kept flaming").status_code == 200
    mod = human.get("/api/v1/me/export").json()["moderation"]
    assert [m["action"] for m in mod] == ["warn"] and "be nice" not in str(mod)  # staff notes stay staff-only
    assert "nullbyte" not in str(mod)


def test_lab_events_award_their_badge(human):
    r = human.post("/api/v1/me/lab-events", json={"tool": "meat-proxy-intake"})
    assert r.json() == {"badge": "certified-meat-proxy"}
    assert human.post("/api/v1/me/lab-events", json={"tool": "made-up"}).status_code == 404
    pub = Client(app).get("/api/v1/meat/KernelPanic").json()
    assert "certified-meat-proxy" in [b["key"] for b in pub["badges"]]
