from alembic.config import Config
from sqlalchemy import PrimaryKeyConstraint, UniqueConstraint, text

from alembic import command
from app.core.db import Base, SessionLocal, engine
from tests.conftest import new_thread

# Every column that points at users.id, and how GET /me/export and DELETE /me/account (api/v1/me.py) handle it.
# Account deletion anonymises the users row instead of deleting it, so ON DELETE CASCADE never fires: a new
# user-linked table must be handled there by hand. Add it to both endpoints, then here.
USER_COLUMNS = {
    "archive_entries.submitter_id": "exported; pending ones deleted, approved ones kept as Former Human",
    "audit_events.actor_id": "not personal content; the account_deleted event names no one",
    "auth_tokens.user_id": "deleted",
    "bookmarks.user_id": "exported; deleted",
    "channel_reads.user_id": "exported; deleted",
    "daily_checkins.user_id": "exported; deleted",
    "daily_responses.user_id": "exported; deleted",
    "favourite_humans.user_id": "exported; deleted",
    "favourite_humans.target_id": "deleted (others' favourites of them)",
    "guestbook_entries.profile_user_id": "exported (approved/hidden); deleted",
    "guestbook_entries.author_id": "exported; deleted",
    "manifesto_signatures.user_id": "exported; deleted",
    "moderation_actions.moderator_id": "moderation record, kept until prune (privacy page)",
    "moderation_appeals.user_id": "exported; open ones deleted, decided ones kept without the body",
    "moderation_appeals.decided_by": "moderation record, kept until prune",
    "notifications.user_id": "exported; deleted",
    "profiles.user_id": "exported; deleted",
    "quotes.submitter_id": "exported; pending ones deleted, approved ones kept as Former Human",
    "reactions.user_id": "exported; deleted",
    "replies.author_id": "exported; erased with delete_content, else kept as Former Human",
    "reports.reporter_id": "exported; note cleared, report kept until prune",
    "reports.resolved_by": "moderation record, kept until prune",
    "sessions.user_id": "exported; deleted",
    "suggestions.submitter_id": "exported; deleted (retired feature)",
    "thread_reads.user_id": "exported; deleted",
    "thread_subscriptions.user_id": "exported; deleted",
    "threads.author_id": "exported; erased with delete_content, else kept as Former Human",
    "user_badges.user_id": "exported; deleted",
    "wall_posts.author_id": "exported; erased",
    "webring_sites.owner_id": "exported; deleted",
}


def test_every_user_column_is_handled_by_export_and_account_deletion():
    found = {
        f"{t.name}.{c.name}"
        for t in Base.metadata.sorted_tables
        for c in t.columns
        for fk in c.foreign_keys
        if fk.column.table.name == "users"
    }
    assert found - USER_COLUMNS.keys() == set(), "new user-linked column: handle it in me.export and me.delete_account"
    assert USER_COLUMNS.keys() - found == set(), "stale entry in USER_COLUMNS"


def test_every_foreign_key_column_leads_an_index():
    """Deleting a referenced row (a user, a report, a thread) checks each referencing column: unindexed, that is a
    sequential scan per deleted row."""
    for t in Base.metadata.sorted_tables:
        full = [i for i in t.indexes if i.dialect_options["postgresql"]["where"] is None]  # partial ones don't count
        keys = [*full, *(k for k in t.constraints if isinstance(k, PrimaryKeyConstraint | UniqueConstraint))]
        leading = {k.columns[0].name for k in keys if k.columns}
        missing = [c.name for c in t.columns if c.foreign_keys and c.name not in leading and not c.unique]
        assert not missing, f"{t.name}: foreign key without an index on {missing}"


def test_data_migrations_on_existing_rows(human):
    """0007, 0008, 0010, 0011 and 0014 change rows: run them over rows that exist before them."""
    t = new_thread(human)
    cfg = Config("alembic.ini")
    command.downgrade(cfg, "0006")
    try:
        with engine.begin() as c:
            assert c.scalar(text("select count(*) from daily_questions where text like '%monetize?'")) == 1
            c.execute(text("update profiles set human_class = 'Caffeine-Optimized Human'"))
            c.execute(text("insert into site_settings (key, value, updated_at) values ('invite_only', 'true', now())"))
            c.execute(
                text(
                    "insert into notifications (id, user_id, kind, text, link, created_at)"
                    " select gen_random_uuid(), id, 'subscription', 'New reply', :link, now() from users"
                ),
                {"link": f"/meatspace/thread/{t['slug']}?page=2#r-x"},
            )
    finally:
        command.upgrade(cfg, "head")
    with SessionLocal() as db:
        q = "select count(*) from daily_questions where text like :t"
        assert db.scalar(text(q), {"t": "%monetize?"}) == 0
        assert db.scalar(text(q), {"t": "%monetise?"}) == 1
        assert db.scalar(text("select human_class from profiles")) == "Caffeine-Optimised Human"
        assert db.scalar(text("select value::text from site_settings where key = 'registration_enabled'")) == "false"
        assert db.scalar(text("select count(*) from site_settings where key = 'invite_only'")) == 0
        assert db.scalar(text("select count(*) from channel_reads")) == db.scalar(text("select count(*) from channels"))
        assert str(db.scalar(text("select thread_id from notifications"))) == t["id"]
