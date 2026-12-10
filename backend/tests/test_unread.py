from sqlalchemy import text

from app.core.db import SessionLocal
from tests.conftest import Client, act, app, make_role, new_thread, register, sql

CHANNEL = "production-is-down"


def state(c: Client, thread: dict) -> dict:
    item = next(t for t in c.get(f"/api/v1/threads?channel={CHANNEL}").json()["items"] if t["id"] == thread["id"])
    return {"new": item["new"], "unread": item["unread"]}


def channel_unread(c: Client) -> int:
    channels = c.get("/api/v1/channels?unread_counts=true").json()
    return next(ch for ch in channels if ch["slug"] == CHANNEL)["unread_threads"]


def test_threads_and_replies_become_unread_and_reading_clears_them(human, other):
    t = new_thread(other)
    assert state(human, t) == {"new": True, "unread": 0}
    assert channel_unread(human) == 1
    assert state(other, t) == {"new": False, "unread": 0}  # your own thread is never unread

    human.get(f"/api/v1/threads/{t['id']}/replies")  # reading the page marks it read
    assert state(human, t) == {"new": False, "unread": 0}
    assert channel_unread(human) == 0

    for body in ("first", "second"):
        assert other.post(f"/api/v1/threads/{t['id']}/replies", json={"body": body}).status_code == 201
    assert human.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "mine"}).status_code == 201
    assert state(human, t) == {"new": False, "unread": 2}  # own reply not counted
    assert channel_unread(human) == 1

    page = human.get(f"/api/v1/threads/{t['id']}/replies").json()["items"]
    assert [(r["body_md"], r["new"]) for r in page] == [("first", True), ("second", True), ("mine", False)]
    assert state(human, t) == {"new": False, "unread": 0}
    assert [r["new"] for r in human.get(f"/api/v1/threads/{t['id']}/replies").json()["items"]] == [False] * 3


def test_first_unread_points_at_the_first_new_reply(human, other):
    t = new_thread(other)
    assert human.get(f"/api/v1/threads/{t['id']}/unread").json() == {"page": 1, "anchor": "op"}  # never opened
    human.get(f"/api/v1/threads/{t['id']}/replies")
    assert human.get(f"/api/v1/threads/{t['id']}/unread").json() == {"page": 1, "anchor": "op"}  # no replies yet
    first = other.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "new one"}).json()
    other.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "newer"})
    assert human.get(f"/api/v1/threads/{t['id']}/unread").json() == {"page": 1, "anchor": f"r-{first['id']}"}
    human.get(f"/api/v1/threads/{t['id']}/replies")
    latest = human.get(f"/api/v1/threads/{t['id']}/replies").json()["items"][-1]["id"]
    assert human.get(f"/api/v1/threads/{t['id']}/unread").json() == {"page": 1, "anchor": f"r-{latest}"}  # all read


def test_first_unread_lands_on_a_later_page(human, other):
    t = new_thread(other)
    human.get(f"/api/v1/threads/{t['id']}/replies")
    with SessionLocal.begin() as db:  # 31 replies by other: the 31st is on page 2
        uid = db.execute(text("select id from users where username = 'nullbyte'")).scalar()
        for i in range(31):
            db.execute(
                text(
                    "insert into replies (id, thread_id, author_id, body_md, body_html, created_at, visibility)"
                    " values (gen_random_uuid(), :t, :u, :b, :b, now() + make_interval(secs => :i), 'visible')"
                ),
                {"t": t["id"], "u": uid, "b": f"reply {i}", "i": i},
            )
    human.get(f"/api/v1/threads/{t['id']}/replies?page=1")  # reads page 1 only
    assert state(human, t) == {"new": False, "unread": 1}
    target = human.get(f"/api/v1/threads/{t['id']}/unread").json()
    assert target["page"] == 2
    assert human.get(f"/api/v1/threads/{t['id']}/replies?page=2").json()["items"][0]["id"] == target["anchor"][2:]
    human.get(f"/api/v1/threads/{t['id']}/replies?page=1")  # going back does not unread page 2
    assert state(human, t) == {"new": False, "unread": 0}


def test_mark_channel_and_everything_read(human, other):
    a = new_thread(other, "One")
    new_thread(other, "Two")
    assert channel_unread(human) == 2
    assert human.post(f"/api/v1/channels/{CHANNEL}/read").status_code == 200
    assert channel_unread(human) == 0 and state(human, a) == {"new": False, "unread": 0}
    other.post(f"/api/v1/threads/{a['id']}/replies", json={"body": "after the mark"})
    assert state(human, a) == {"new": False, "unread": 1}
    assert human.post(f"/api/v1/channels/{CHANNEL}/read").status_code == 200
    page = human.get(f"/api/v1/threads/{a['id']}/replies").json()["items"]  # the channel mark counts inside too
    assert [r["new"] for r in page] == [False]
    assert human.get(f"/api/v1/threads/{a['id']}/unread").json()["anchor"] == f"r-{page[0]['id']}"
    assert human.post("/api/v1/channels/read").status_code == 200
    assert channel_unread(human) == 0
    assert human.post("/api/v1/channels/nope/read").status_code == 404


def test_mark_all_read_covers_disabled_channels(human, other):
    new_thread(other)
    sql("update channels set enabled = false where slug = :s", s=CHANNEL)
    assert human.post("/api/v1/channels/read").status_code == 200
    sql("update channels set enabled = true where slug = :s", s=CHANNEL)
    assert channel_unread(human) == 0


def test_replies_from_deleted_accounts_still_count(human, other):
    t = new_thread(human)
    other.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "before I go"})
    sql("update replies set author_id = null")
    assert state(human, t) == {"new": False, "unread": 1}


def test_moving_a_thread_keeps_what_was_read(human, other):

    t = new_thread(other)
    other.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "old news"})
    assert human.post(f"/api/v1/channels/{CHANNEL}/read").status_code == 200
    make_role("KernelPanic", "admin")
    assert act(human, "move", "thread", t["id"], channel="meta").status_code == 200
    item = next(x for x in human.get("/api/v1/threads?channel=meta").json()["items"] if x["id"] == t["id"])
    assert (item["new"], item["unread"]) == (False, 0)


def test_hidden_replies_do_not_count(human, other):
    t = new_thread(other)
    human.get(f"/api/v1/threads/{t['id']}/replies")
    r = other.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "spam"}).json()
    sql("update replies set visibility = 'hidden' where id = :i", i=r["id"])
    assert state(human, t) == {"new": False, "unread": 0}


def test_counts_only_when_asked(human, other):
    new_thread(other)
    assert "unread_threads" not in human.get("/api/v1/channels").json()[0]


def test_a_new_member_does_not_start_with_everything_unread(human):
    new_thread(human)
    newcomer = register(Client(app), "newcomer", "newcomer@example.org")
    assert channel_unread(newcomer) == 0


def test_anonymous_lists_carry_no_read_state(other):
    new_thread(other)
    anon = Client(app)
    assert "unread" not in anon.get("/api/v1/threads").json()["items"][0]
    assert "unread_threads" not in anon.get("/api/v1/channels?unread_counts=true").json()[0]
    assert anon.post("/api/v1/channels/read").status_code == 401


def test_moving_a_never_opened_thread_keeps_it_new(human, other):

    make_role("KernelPanic", "admin")
    assert human.post(f"/api/v1/channels/{CHANNEL}/read").status_code == 200
    t = new_thread(other)
    assert act(human, "move", "thread", t["id"], channel="meta").status_code == 200
    item = next(x for x in human.get("/api/v1/threads?channel=meta").json()["items"] if x["id"] == t["id"])
    assert item["new"] is True


def test_a_reply_sharing_the_time_of_the_last_one_on_a_page_stays_unread(human, other):
    t = new_thread(other)
    human.get(f"/api/v1/threads/{t['id']}/replies")
    with SessionLocal.begin() as db:  # 31 replies; the 30th and 31st were written in the same microsecond
        uid = db.execute(text("select id from users where username = 'nullbyte'")).scalar()
        for i in range(31):
            db.execute(
                text(
                    "insert into replies (id, thread_id, author_id, body_md, body_html, created_at, visibility)"
                    " values (gen_random_uuid(), :t, :u, :b, :b, now() + make_interval(secs => least(:i, 29)),"
                    " 'visible')"
                ),
                {"t": t["id"], "u": uid, "b": f"reply {i}", "i": i},
            )
    page1 = human.get(f"/api/v1/threads/{t['id']}/replies?page=1").json()["items"]
    assert state(human, t)["unread"] >= 1  # the one on page 2 was not seen
    page2 = human.get(f"/api/v1/threads/{t['id']}/replies?page=2").json()["items"]
    assert {r["id"] for r in page1}.isdisjoint(r["id"] for r in page2)  # ties sort the same way every time
    assert state(human, t)["unread"] == 0


def test_last_activity_is_never_before_the_newest_reply(human, other):
    t = new_thread(other)
    human.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "first"})
    with SessionLocal() as db:
        row = db.execute(
            text(
                "select t.last_activity_at, max(r.created_at) from threads t join replies r on r.thread_id = t.id"
                " where t.id = :t group by t.id"
            ),
            {"t": t["id"]},
        ).one()
    assert row[0] >= row[1]


def test_a_channel_read_before_a_move_does_not_cover_the_moved_thread(human, other):

    t = new_thread(other)
    human.get(f"/api/v1/threads/{t['id']}/replies")  # opened, then a reply the human has not seen
    other.post(f"/api/v1/threads/{t['id']}/replies", json={"body": "unseen"})
    assert human.post("/api/v1/channels/meta/read").status_code == 200
    make_role("KernelPanic", "admin")
    assert act(human, "move", "thread", t["id"], channel="meta").status_code == 200
    item = next(x for x in human.get("/api/v1/threads?channel=meta").json()["items"] if x["id"] == t["id"])
    assert item["unread"] == 1
    assert human.get(f"/api/v1/threads/{t['id']}/unread").json()["anchor"].startswith("r-")
    assert human.post("/api/v1/channels/meta/read").status_code == 200  # a mark after the move covers it again
    item = next(x for x in human.get("/api/v1/threads?channel=meta").json()["items"] if x["id"] == t["id"])
    assert item["unread"] == 0
