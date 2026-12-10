def test_prune_drops_closed_moderation_records_after_a_year(human):
    from datetime import UTC, datetime, timedelta

    from sqlalchemy import func, select

    from app.cli import prune
    from app.core.db import SessionLocal
    from app.models import ModerationAction, Report, User

    with SessionLocal() as db:
        uid = db.scalar(select(User.id))
        old = datetime.now(UTC) - timedelta(days=400)
        for status in ("open", "resolved"):
            db.add(
                Report(
                    reporter_id=uid,
                    target_type="profile",
                    target_id=uid,
                    category="spam",
                    status=status,
                    created_at=old,
                )
            )
        db.add(Report(reporter_id=uid, target_type="profile", target_id=uid, category="spam", status="resolved"))
        db.add(ModerationAction(moderator_id=uid, action="hide", target_type="profile", target_id=uid, created_at=old))
        db.commit()
    prune()
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(ModerationAction)) == 0
        assert sorted(db.scalars(select(Report.status))) == ["open", "resolved"]  # old open kept, recent closed kept


def test_prune_keeps_the_history_of_members_still_suspended(human, other):
    from datetime import UTC, datetime, timedelta

    from sqlalchemy import text

    from app.cli import prune
    from app.core.db import SessionLocal

    with SessionLocal.begin() as db:
        db.execute(
            text(
                "insert into moderation_actions (id, action, target_type, target_id, created_at)"
                " select gen_random_uuid(), 'suspend', 'profile', id, :old from users"
            ),
            {"old": datetime.now(UTC) - timedelta(days=400)},
        )
        db.execute(  # a closed report about each member, and a decided appeal by each
            text(
                "insert into reports (id, reporter_id, target_type, target_id, category, status, created_at)"
                " select gen_random_uuid(), id, 'profile', id, 'spam', 'resolved', :old from users"
            ),
            {"old": datetime.now(UTC) - timedelta(days=400)},
        )
        db.execute(
            text(
                "insert into moderation_appeals (id, user_id, body, status, created_at)"
                " select gen_random_uuid(), id, 'Let me back in.', 'upheld', :old from users"
            ),
            {"old": datetime.now(UTC) - timedelta(days=400)},
        )
        db.execute(text("update users set status = 'suspended' where username = 'nullbyte'"))
    prune()
    with SessionLocal() as db:
        for sql in (
            "select u.username from moderation_actions m join users u on u.id = m.target_id",
            "select u.username from reports r join users u on u.id = r.target_id",
            "select u.username from moderation_appeals a join users u on u.id = a.user_id",
        ):
            assert list(db.execute(text(sql)).scalars()) == ["nullbyte"], sql


def test_prune_keeps_used_tokens_until_they_expire(human):
    from sqlalchemy import text

    from app.cli import prune
    from app.core.db import SessionLocal

    def used_tokens() -> int:
        with SessionLocal() as db:
            return db.execute(text("select count(*) from auth_tokens where used_at is not null")).scalar() or 0

    assert used_tokens() == 1  # the human fixture verified its email
    prune()
    assert used_tokens() == 1  # a second click on the link can still say "already verified"


def test_prune_drops_guestbook_ip_hashes_after_two_days(human):
    from datetime import UTC, datetime, timedelta

    from sqlalchemy import select

    from app.cli import prune
    from app.core.db import SessionLocal
    from app.models import GuestbookEntry

    with SessionLocal.begin() as db:
        for days, msg in ((3, "old"), (0, "new")):
            created = datetime.now(UTC) - timedelta(days=days)
            db.add(GuestbookEntry(name="Visitor", message=msg, ip_hash="abc123", created_at=created))
    prune()
    with SessionLocal() as db:
        assert dict(db.execute(select(GuestbookEntry.message, GuestbookEntry.ip_hash)).all()) == {
            "old": None,
            "new": "abc123",
        }


def test_prune_deletes_stale_accounts_in_batches_and_old_audit_events(client, monkeypatch):
    from sqlalchemy import text

    import app.cli
    from app.core.db import SessionLocal
    from tests.conftest import register

    register(client, "fresh", verify=False)
    with SessionLocal.begin() as db:
        db.execute(
            text(
                "insert into users (id, username, username_lower, role, status, created_at)"
                " select gen_random_uuid(), 'bot' || g, 'bot' || g, 'member', 'active', now() - interval '8 days'"
                " from generate_series(1, 5) g"
            )
        )
        db.execute(
            text(
                "insert into audit_events (id, event, details, created_at)"
                " values (gen_random_uuid(), 'old', '{}', now() - interval '13 months'),"
                " (gen_random_uuid(), 'recent', '{}', now() - interval '11 months')"
            )
        )
    monkeypatch.setattr(app.cli, "PRUNE_BATCH", 2)
    app.cli.prune()
    with SessionLocal() as db:
        assert list(db.scalars(text("select username from users"))) == ["fresh"]
        assert list(db.scalars(text("select event from audit_events"))) == ["recent"]


def test_prune_drops_only_read_markers_that_say_nothing_more(human, other):
    from sqlalchemy import text

    from app.cli import prune
    from app.core.db import SessionLocal
    from tests.conftest import new_thread, sql

    kept, covered, erased = (new_thread(other, title=f"Thread {n}") for n in "abc")
    for t in (kept, covered, erased):
        human.get(f"/api/v1/threads/{t['id']}/replies")  # sets a read marker
    other.delete(f"/api/v1/threads/{erased['id']}")
    sql("update thread_reads set read_at = now() - interval '1 day' where thread_id = :t", t=covered["id"])
    sql("delete from channel_reads")
    sql(
        "insert into channel_reads (user_id, channel_id, read_at)"
        " select user_id, (select channel_id from threads where id = :t), now() - interval '1 hour'"
        " from thread_reads where thread_id = :t",
        t=covered["id"],
    )
    prune()
    with SessionLocal() as db:
        left = {str(t) for t in db.scalars(text("select thread_id from thread_reads"))}
    assert left == {kept["id"]}


def test_saving_a_setting_moves_its_updated_at():
    from datetime import UTC, datetime, timedelta

    from app.core.db import SessionLocal
    from app.models import SiteSetting
    from app.services import settings

    with SessionLocal.begin() as db:
        settings.set_many(db, {"maintenance_mode": False})
    with SessionLocal.begin() as db:
        db.get(SiteSetting, "maintenance_mode").updated_at = datetime.now(UTC) - timedelta(days=1)
    with SessionLocal.begin() as db:
        settings.set_many(db, {"maintenance_mode": True})
    with SessionLocal() as db:
        assert db.get(SiteSetting, "maintenance_mode").updated_at > datetime.now(UTC) - timedelta(minutes=1)
