import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.core.db import SessionLocal
from tests.conftest import Client, act, age_account, app, make_role, new_thread, register, sql


def test_unverified_cannot_post(client):
    register(client, verify=False)
    r = client.post("/api/v1/threads", json={"channel": "meta", "title": "hello", "body": "x"})
    assert r.status_code == 403
    assert client.post("/api/v1/wall", json={"body": "hi"}).status_code == 403


def test_thread_reply_flow_and_signals(human, other):
    t = new_thread(human)
    assert t["slug"].startswith("1-dns") and "<strong>DNS</strong>" in t["body_html"]
    r = other.post(f"/api/v1/threads/{t['slug']}/replies", json={"body": "Have you tried turning it off?"})
    assert r.status_code == 201
    q = other.post(f"/api/v1/threads/{t['slug']}/replies", json={"body": "quoting", "quote_reply_id": r.json()["id"]})
    assert q.json()["quote_reply_id"] == r.json()["id"]
    page = Client(app).get(f"/api/v1/threads/{t['slug']}/replies").json()
    assert page["total"] == 2 and [i["position"] for i in page["items"]] == [1, 2]
    sig = human.get("/api/v1/signals").json()
    assert sig["unread"] >= 1 and "replied" in sig["items"][-1]["text"]
    assert human.get("/api/v1/auth/me").json()["unread_signals"] == sig["unread"]  # header badge
    human.post("/api/v1/signals/read-all")
    assert human.get("/api/v1/signals").json()["unread"] == 0
    assert human.get("/api/v1/auth/me").json()["unread_signals"] == 0
    listing = Client(app).get("/api/v1/threads?channel=production-is-down").json()
    assert listing["items"][0]["reply_count"] == 2


def test_cannot_edit_or_delete_others_content(human, other):
    t = new_thread(human)
    assert other.patch(f"/api/v1/threads/{t['id']}", json={"title": "pwned!!"}).status_code == 404
    assert other.delete(f"/api/v1/threads/{t['id']}").status_code == 404
    r = human.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "mine"}).json()
    assert other.patch(f"/api/v1/replies/{r['id']}", json={"body": "nope"}).status_code == 404
    assert other.delete(f"/api/v1/replies/{r['id']}").status_code == 404
    assert human.patch(f"/api/v1/replies/{r['id']}", json={"body": "edited"}).json()["edited_at"]


def test_deleted_reply_keeps_placeholder(human):
    t = new_thread(human)
    r = human.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "secret oops"}).json()
    human.delete(f"/api/v1/replies/{r['id']}")
    items = Client(app).get(f"/api/v1/threads/{t['id']}/replies").json()["items"]
    assert items[0]["visibility"] == "deleted" and items[0]["body_md"] == "" and items[0]["author"] is None


def test_markdown_is_sanitized():
    from app.core.markdown import render

    evil = "<script>alert(1)</script> [x](javascript:alert(1)) ![img](http://track.er/p.png) <img src=x onerror=1>"
    html = render(evil + " [ok](https://example.org)")
    assert 'rel="nofollow ugc noopener noreferrer"' in html
    assert "<script" not in html and 'href="javascript' not in html and "<img" not in html


def test_reactions_bounded_and_toggle(human, other):
    t = new_thread(human)
    for kind in ("relatable", "skill-issue", "needs-coffee"):
        assert (
            other.post(
                "/api/v1/reactions", json={"target_type": "thread", "target_id": t["id"], "kind": kind}
            ).status_code
            == 201
        )
    assert (
        other.post(
            "/api/v1/reactions", json={"target_type": "thread", "target_id": t["id"], "kind": "human-error"}
        ).status_code
        == 422
    )
    assert (
        other.post(
            "/api/v1/reactions", json={"target_type": "thread", "target_id": t["id"], "kind": "upvote"}
        ).status_code
        == 422
    )
    got = other.get(f"/api/v1/threads/{t['id']}").json()["reactions"]
    assert got["counts"]["relatable"] == 1 and "relatable" in got["mine"]
    other.request(
        "DELETE", "/api/v1/reactions", json={"target_type": "thread", "target_id": t["id"], "kind": "relatable"}
    )
    assert "relatable" not in other.get(f"/api/v1/threads/{t['id']}").json()["reactions"]["counts"]


def test_search_excludes_hidden(human):
    new_thread(human, title="Kubernetes for a static page", body="I regret everything")
    new_thread(human, title="Secret plans", body="kubernetes again")
    human.post("/api/v1/wall", json={"body": "kubernetes is my cardio"})
    res = Client(app).get("/api/v1/search?q=kubernetes").json()
    assert res["total"] == 3
    make_role("KernelPanic", "moderator")
    tid = [i for i in Client(app).get("/api/v1/threads").json()["items"] if i["title"] == "Secret plans"][0]["id"]
    act(human, "hide", "thread", tid)
    assert Client(app).get("/api/v1/search?q=kubernetes").json()["total"] == 2
    assert Client(app).get(f"/api/v1/threads/{tid}").status_code == 404


def test_pagination_bounds(client):
    assert client.get("/api/v1/threads?per_page=500").status_code == 422
    assert client.get("/api/v1/threads?page=0").status_code == 422
    assert client.get("/api/v1/threads?page=10000").status_code == 200  # "oldest first" reaches old threads
    assert client.get("/api/v1/threads?page=10001").status_code == 422
    for path in ("meat", "archive"):
        assert client.get(f"/api/v1/{path}?page=500").status_code == 200, path
        assert client.get(f"/api/v1/{path}?page=501").status_code == 422, path
    for path in ("wall", "guestbook"):  # no cap: their page links reach the oldest post
        assert client.get(f"/api/v1/{path}?page=501").status_code == 200, path


def test_search_is_rate_limited(client):
    for _ in range(30):
        assert client.get("/api/v1/search?q=kubernetes").status_code == 200
    assert client.get("/api/v1/search?q=kubernetes").status_code == 429


def test_wall_and_replies(human, other):
    w = human.post("/api/v1/wall", json={"body": "Spent three hours automating a four-minute task."}).json()
    assert other.post(f"/api/v1/wall/{w['number']}/replies", json={"body": "relatable"}).status_code == 201
    got = Client(app).get(f"/api/v1/wall/{w['number']}").json()
    assert got["reply_count"] == 1 and got["replies"][0]["body"] == "relatable"
    assert human.post("/api/v1/wall", json={"body": "x" * 501}).status_code == 422
    assert other.delete(f"/api/v1/wall/{w['id']}").status_code == 404
    badges = Client(app).get("/api/v1/meat/kernelpanic").json()["badges"]
    assert "first-transmission" in [b["key"] for b in badges]


def test_new_accounts_cannot_post_links(human):
    r = human.post("/api/v1/wall", json={"body": "buy now https://spam.example"})
    assert r.status_code == 422 and "New biological nodes" in r.json()["detail"]


def test_reply_count_survives_concurrency_and_tracks_visibility(human):
    import threading

    t = new_thread(human)
    repliers = []
    for i in range(6):
        with SessionLocal() as db:
            db.execute(text("DELETE FROM rate_limit_hits"))  # registration is limited per IP
            db.commit()
        repliers.append(register(Client(app), f"racer{i}", f"racer{i}@example.org"))
    gate = threading.Barrier(len(repliers))

    def reply(c):
        gate.wait()
        assert c.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "me too"}).status_code == 201

    workers = [threading.Thread(target=reply, args=(c,)) for c in repliers]
    [w.start() for w in workers]
    [w.join() for w in workers]
    count = lambda: human.get(f"/api/v1/threads/{t['id']}").json()["reply_count"]  # noqa: E731
    assert count() == 6

    first, second = human.get(f"/api/v1/threads/{t['id']}/replies").json()["items"][:2]
    author = next(c for c in repliers if c.get("/api/v1/auth/me").json()["username"] == first["author"]["username"])
    assert author.delete(f"/api/v1/replies/{first['id']}").status_code == 200
    assert count() == 5
    make_role("KernelPanic", "moderator")
    act = {"target_type": "reply", "target_id": second["id"], "reason": "spam"}
    human.post("/api/v1/admin/moderation/actions", json={"action": "hide", **act})
    human.post("/api/v1/admin/moderation/actions", json={"action": "hide", **act})  # second hide changes nothing
    assert count() == 4
    human.post("/api/v1/admin/moderation/actions", json={"action": "restore", **act})
    assert count() == 5


def test_locked_thread_blocks_reply_edits(human, other):
    t = new_thread(human)
    r = other.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "first"}).json()
    make_role("KernelPanic", "moderator")
    act(human, "lock", "thread", t["id"], reason="done")
    assert other.patch(f"/api/v1/replies/{r['id']}", json={"body": "rewritten"}).status_code == 409


def test_bad_refs_are_404_not_500(human):
    anon = Client(app, raise_server_exceptions=False)
    assert anon.get("/api/v1/wall/abc").status_code == 404
    assert anon.get("/api/v1/wall/%C2%B2").status_code == 404  # "²".isdigit() is True
    assert human.delete("/api/v1/me/sessions/not-a-uuid").status_code == 422
    assert human.request("DELETE", "/api/v1/me/account", json={"password": "correct horse battery"}).status_code == 200
    for path in ("/api/v1/threads?author=deleted_1", "/api/v1/wall?author=deleted_1"):
        r = anon.get(path)
        assert r.status_code == 200 and r.json()["total"] == 0


def test_random_thread_and_wall_skip_hidden(human):

    anon = Client(app)
    assert anon.get("/api/v1/threads/random").status_code == 404
    assert anon.get("/api/v1/wall/random").status_code == 404
    t = human.post("/api/v1/threads", json={"channel": "meta", "title": "Hello", "body": "hi"}).json()
    w = human.post("/api/v1/wall", json={"body": "hello wall"}).json()
    assert anon.get("/api/v1/threads/random").json() == {"slug": t["slug"]}
    assert anon.get("/api/v1/wall/random").json() == {"number": w["number"]}
    human.delete(f"/api/v1/threads/{t['slug']}")
    assert anon.get("/api/v1/threads/random").status_code == 404


def test_deleted_content_cannot_be_hidden_then_restored(human, other):
    t = new_thread(human)
    r = other.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "oops"}).json()
    assert other.delete(f"/api/v1/replies/{r['id']}").status_code == 200
    make_role("KernelPanic", "moderator")
    act = {"target_type": "reply", "target_id": r["id"], "reason": "x"}
    assert human.post("/api/v1/admin/moderation/actions", json={"action": "hide", **act}).status_code == 422
    assert human.post("/api/v1/admin/moderation/actions", json={"action": "restore", **act}).status_code == 422
    assert human.get(f"/api/v1/threads/{t['id']}/replies").json()["items"][0]["visibility"] == "deleted"


def test_account_deletion_with_content_lowers_reply_counts(human, other):
    t = new_thread(human)
    for _ in range(2):
        other.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "me"})
    human.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "mine"})
    gone = other.request(
        "DELETE", "/api/v1/me/account", json={"password": "correct horse battery", "delete_content": True}
    )
    assert gone.status_code == 200
    assert human.get(f"/api/v1/threads/{t['id']}").json()["reply_count"] == 1


def test_rss_drops_xml_invalid_characters(human):
    from xml.etree import ElementTree

    new_thread(human, title="Bell \x07 title", body="vertical \x0b tab")
    ElementTree.fromstring(Client(app).get("/api/v1/feeds/meatspace.xml").content)  # raises if invalid


def _react(c, target_type, target_id):
    return c.post("/api/v1/reactions", json={"target_type": target_type, "target_id": target_id, "kind": "relatable"})


def test_disabled_channel_is_closed_to_members_but_not_staff(human, other):
    t = new_thread(human, channel="meta")
    r = other.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "first!"}).json()
    human.put(f"/api/v1/threads/{t['id']}/bookmark")
    sql("update channels set enabled = false where slug = 'meta'")
    for c in (Client(app), other):
        assert c.get(f"/api/v1/threads/{t['slug']}").status_code == 404
        assert c.get(f"/api/v1/threads/{t['slug']}/replies").status_code == 404
    assert other.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "again"}).status_code == 404
    assert other.patch(f"/api/v1/replies/{r['id']}", json={"body": "edited"}).status_code == 404
    assert _react(other, "thread", t["id"]).status_code == 404
    assert _react(human, "reply", r["id"]).status_code == 404
    assert human.get("/api/v1/me/bookmarks").json()["items"] == []
    make_role("nullbyte", "moderator")
    assert other.get(f"/api/v1/threads/{t['slug']}").status_code == 200


def test_hidden_or_deleted_thread_blocks_reply_edits_and_reactions(human, other):
    t = new_thread(human)
    r = other.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "a reply"}).json()
    sql("update threads set visibility = 'hidden' where id = :id", id=t["id"])
    assert other.patch(f"/api/v1/replies/{r['id']}", json={"body": "sneaky edit"}).status_code == 404
    assert _react(human, "reply", r["id"]).status_code == 404
    sql("update threads set visibility = 'visible' where id = :id", id=t["id"])
    assert _react(human, "reply", r["id"]).status_code == 201
    human.delete(f"/api/v1/threads/{t['id']}")
    assert other.patch(f"/api/v1/replies/{r['id']}", json={"body": "after deletion"}).status_code == 404


def test_wall_post_time_is_required():
    sql = "insert into wall_posts (id, body, created_at, visibility) values (gen_random_uuid(), 'x', null, 'visible')"
    with SessionLocal() as db, pytest.raises(IntegrityError):
        db.execute(text(sql))


def test_quote_of_a_reply_on_another_page_links_to_that_page(human):
    t = human.post("/api/v1/threads", json={"channel": "meta", "title": "long thread", "body": "x"}).json()
    first = human.post(f"/api/v1/threads/{t['slug']}/replies", json={"body": "reply 1"}).json()
    with SessionLocal() as db:  # 30 more replies without tripping the hourly limit
        tid = db.execute(text("select id from threads where slug = :s"), {"s": t["slug"]}).scalar()
        uid = db.execute(text("select id from users where username_lower = 'kernelpanic'")).scalar()
        for i in range(30):
            db.execute(
                text(
                    "insert into replies (id, thread_id, author_id, body_md, body_html, visibility, created_at)"
                    " values (gen_random_uuid(), :t, :u, :b, :b, 'visible', clock_timestamp())"  # after reply 1
                ),
                {"t": tid, "u": uid, "b": f"filler {i}"},
            )
        db.commit()
    human.post(f"/api/v1/threads/{t['slug']}/replies", json={"body": "quoting", "quote_reply_id": first["id"]})
    last = Client(app).get(f"/api/v1/threads/{t['slug']}/replies?page=2").json()["items"][-1]
    assert last["quote_reply_id"] == first["id"] and last["quote_page"] == 1


def test_a_slug_of_32_hex_characters_still_opens(human):
    t = human.post("/api/v1/threads", json={"channel": "production-is-down", "title": "Hex", "body": "x"}).json()
    sql(
        "update threads set slug = '1-deadbeefcafebabe-deadbeefcafebab' where id = :i", i=t["id"]
    )  # dashes aside, 32 hex characters: UUID() would read it as an id
    assert human.get("/api/v1/threads/1-deadbeefcafebabe-deadbeefcafebab").json()["id"] == t["id"]
    assert human.get(f"/api/v1/threads/{t['id'].upper()}").status_code == 200


def test_staff_reply_in_a_hidden_thread_signals_nobody(human, other):

    make_role("KernelPanic", "admin")
    t = other.post("/api/v1/threads", json={"channel": "production-is-down", "title": "Gone", "body": "x"}).json()
    assert act(human, "hide", "thread", t["id"]).status_code == 200
    before = other.get("/api/v1/signals").json()["unread"]  # the "your thread was hidden" notice
    assert human.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "staff note"}).status_code == 201
    assert other.get("/api/v1/signals").json()["unread"] == before


def test_an_action_naming_a_missing_report_is_a_404(human, other):

    make_role("KernelPanic", "admin")
    t = other.post("/api/v1/threads", json={"channel": "production-is-down", "title": "Pin me", "body": "x"}).json()
    r = act(human, "pin", "thread", t["id"], report_id=str(uuid.uuid4()))
    assert r.status_code == 404 and "Report" in r.json()["detail"]


def test_edits_count_links_in_the_whole_post(human):

    age_account("KernelPanic")
    links = " ".join(f"https://a{i}.example" for i in range(5))
    t = human.post("/api/v1/threads", json={"channel": "production-is-down", "title": "Links", "body": "x"}).json()
    assert (
        human.patch(
            f"/api/v1/threads/{t['id']}", json={"title": "Two https://t1.example https://t2.example"}
        ).status_code
        == 200
    )
    assert human.patch(f"/api/v1/threads/{t['id']}", json={"body": links}).status_code == 422  # 2 + 5 > 5


def test_thread_edits_need_something_and_staff_may_edit_locked(human):

    make_role("KernelPanic", "admin")
    t = human.post("/api/v1/threads", json={"channel": "production-is-down", "title": "Mine", "body": "x"}).json()
    assert human.patch(f"/api/v1/threads/{t['id']}", json={}).status_code == 422
    assert act(human, "lock", "thread", t["id"]).status_code == 200
    assert human.patch(f"/api/v1/threads/{t['id']}", json={"body": "fixed typo"}).status_code == 200


def test_hiding_a_thread_clears_its_reply_notices_and_notifies_once(human, other):

    t = other.post("/api/v1/threads", json={"channel": "production-is-down", "title": "Hide me", "body": "x"}).json()
    human.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "a reply"})  # human now follows the thread
    other.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "and another"})
    assert any(s["kind"] == "subscription" for s in human.get("/api/v1/signals").json()["items"])
    make_role("KernelPanic", "admin")
    assert act(human, "hide", "thread", t["id"]).status_code == 200
    assert act(human, "hide", "thread", t["id"]).status_code == 200  # a second moderator, same thread
    assert not any(s["kind"] == "subscription" for s in human.get("/api/v1/signals").json()["items"])
    kinds = [s["kind"] for s in other.get("/api/v1/signals").json()["items"]]
    assert kinds.count("moderation") == 1


def test_escalating_a_closed_report_is_refused(human, other):

    t = other.post("/api/v1/threads", json={"channel": "production-is-down", "title": "Spam?", "body": "x"}).json()
    human.post("/api/v1/reports", json={"target_type": "thread", "target_id": t["id"], "category": "spam"})
    make_role("KernelPanic", "admin")
    rid = human.get("/api/v1/admin/reports").json()["items"][0]["id"]
    assert act(human, "dismiss_report", "report", rid).status_code == 200
    assert act(human, "escalate", "report", rid).status_code == 409


def test_profile_search_takes_percent_and_underscore_literally(human, other):
    found = human.get("/api/v1/search?q=%25%25&kind=profiles").json()
    assert found["total"] == 0  # "%%" used to become an empty pattern and list every profile


def test_huge_page_numbers_are_refused_not_crashed(client):
    for path in ("wall", "guestbook"):
        assert client.get(f"/api/v1/{path}?page=400000000000000000").status_code == 422, path


def test_bookmarks_are_paged(human):
    t = human.post("/api/v1/threads", json={"channel": "production-is-down", "title": "Keep", "body": "x"}).json()
    assert human.put(f"/api/v1/threads/{t['id']}/bookmark").status_code == 200
    page = human.get("/api/v1/me/bookmarks?per_page=1").json()
    assert (page["total"], page["pages"], page["items"][0]["id"]) == (1, 1, t["id"])


def test_an_author_who_unsubscribes_hears_nothing(human, other):
    t = human.post("/api/v1/threads", json={"channel": "meta", "title": "Quiet please", "body": "x"}).json()
    other.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "first"})
    assert [s["kind"] for s in human.get("/api/v1/signals").json()["items"]] == ["thread_reply"]
    assert human.put(f"/api/v1/threads/{t['id']}/subscription?on=false").status_code == 200
    other.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "second"})
    assert human.get("/api/v1/signals").json()["total"] == 1


def test_first_unread_skips_a_deleted_last_reply(human, other):
    t = other.post("/api/v1/threads", json={"channel": "meta", "title": "Read it all", "body": "x"}).json()
    keep = other.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "stays"}).json()
    gone = other.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "goes"}).json()
    human.get(f"/api/v1/threads/{t['id']}/replies")  # everything read
    assert other.delete(f"/api/v1/replies/{gone['id']}").status_code == 200
    assert human.get(f"/api/v1/threads/{t['id']}/unread").json()["anchor"] == f"r-{keep['id']}"


def test_threads_with_the_same_time_page_without_repeats(human):
    for i in range(6):
        human.post("/api/v1/threads", json={"channel": "meta", "title": f"Twin {i}", "body": "x"})
    sql("update threads set last_activity_at = '2026-01-01', created_at = '2026-01-01'")
    for sort in ("activity", "newest"):
        seen = [
            human.get(f"/api/v1/threads?sort={sort}&per_page=1&page={p}").json()["items"][0]["id"] for p in range(1, 7)
        ]
        assert len(set(seen)) == 6, sort


def test_a_long_post_in_four_byte_characters_fits(human):
    body = "🥩" * 20000  # ~80 KB as JSON bytes, within the 20,000-character limit
    r = human.post("/api/v1/threads", json={"channel": "meta", "title": "Meat", "body": body})
    assert r.status_code == 201, r.text


def test_account_deletion_with_content_removes_signals_about_its_threads(human, other):
    t = new_thread(other)
    human.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "hello"})  # other's thread_reply signal
    human.put(f"/api/v1/threads/{t['id']}/subscription")
    other.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "hi back"})  # human's subscription signal
    assert any(s["kind"] == "subscription" for s in human.get("/api/v1/signals").json()["items"])
    gone = other.request(
        "DELETE", "/api/v1/me/account", json={"password": "correct horse battery", "delete_content": True}
    )
    assert gone.status_code == 200
    assert not any("/meatspace/thread/" in (s["link"] or "") for s in human.get("/api/v1/signals").json()["items"])


def test_toggles_and_a_double_submitted_reply_are_idempotent(human, other):
    t = new_thread(human)
    for _ in range(2):
        assert other.put(f"/api/v1/threads/{t['id']}/bookmark").status_code == 200
        assert other.put(f"/api/v1/threads/{t['id']}/subscription").status_code == 200
    first, again = (other.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "same"}) for _ in range(2))
    assert first.status_code == again.status_code == 201
    assert first.json()["id"] == again.json()["id"]
    assert human.get(f"/api/v1/threads/{t['id']}").json()["reply_count"] == 1
    assert other.put(f"/api/v1/threads/{t['id']}/bookmark?on=false").status_code == 200
    assert other.get("/api/v1/me/bookmarks").json()["total"] == 0


def test_one_open_report_per_target_and_one_open_appeal_in_the_schema(human, other):
    for stmt in (
        "insert into reports (id, reporter_id, target_type, target_id, category, status, created_at)"
        " select gen_random_uuid(), id, 'profile', id, 'spam', 'open', now() from users, generate_series(1, 2)",
        "insert into moderation_appeals (id, user_id, body, status, created_at)"
        " select gen_random_uuid(), id, 'Let me back in.', 'open', now() from users, generate_series(1, 2)",
        "update users set username_lower = 'Nullbyte' where username = 'nullbyte'",
    ):
        with pytest.raises(IntegrityError):
            sql(stmt)
