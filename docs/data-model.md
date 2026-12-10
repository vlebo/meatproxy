# Data model

All primary keys are UUIDs, except the composite keys of read markers and favourites. Public identifiers are
separate: `users.meat_number` (rendered `meat_000042`), `threads.number` + `slug`, `wall_posts.number`,
`guestbook_entries.number`, `archive_entries.number`, `quotes.number`, `webring_sites.number`. Timestamps are UTC
(`timestamptz`). Schema is defined in `backend/app/models/` and created by Alembic (`backend/alembic/versions/`).
Every foreign-key column has an index (`tests/test_schema.py` checks it).

| Table | Purpose / notable constraints |
|---|---|
| `users` | account; `username_lower` and `email_lower` UNIQUE and CHECKed to equal `lower()` of the original; role/status CHECKs; restriction and suspension timestamps |
| `profiles` | 1:1 with users; all optional public fields, avatar config (JSON), privacy flags, theme, signal preferences, MeatPage settings |
| `sessions` | HMAC'd session token, expiry, last use, short user-agent |
| `auth_tokens` | verify, reset and email-change tokens (hashed, expiring, single use) |
| `user_badges` | earned badges, `UNIQUE(user_id, badge_key)`, hideable |
| `favourite_humans` | one-way favourites on a MeatPage, PK `(user_id, target_id)` |
| `manifesto_signatures` | one row per signer (PK = user_id) |
| `daily_checkins` | `UNIQUE(user_id, day)`, `public` flag excluded from aggregates when false |
| `daily_questions` | curated questions; `scheduled_for` UNIQUE pins a question to a date, otherwise deterministic rotation |
| `daily_responses` | `UNIQUE(user_id, day)` |
| `channels` | Meatspace channels, admin-managed |
| `threads` / `replies` | Markdown source + sanitized HTML, visibility state, generated `tsvector` + GIN index; `threads(channel_id, last_activity_at)` and `replies(thread_id, created_at, id)` indexes. `threads.reply_count` and `last_activity_at` are denormalised and kept in SQL by the write paths |
| `thread_subscriptions`, `bookmarks` | `UNIQUE(user_id, thread_id)` |
| `thread_reads`, `channel_reads` | read markers for unread tracking, PK `(user_id, thread_id)` / `(user_id, channel_id)` |
| `wall_posts` | transmissions and their replies (`parent_id`), 500-char CHECK, tsvector |
| `reactions` | `UNIQUE(user, target_type, target_id, kind)`; max 3 per user per item enforced in the service |
| `guestbook_entries` | `profile_user_id NULL` = site guestbook; status pending/approved/rejected/hidden; keyed IP hash |
| `archive_entries`, `quotes`, `webring_sites` | submissions and published entries in one table, status-gated |
| `notifications` | signals; reply signals carry `thread_id` (CASCADE), so erasing or hiding a thread removes them by key |
| `reports`, `moderation_actions`, `moderation_appeals`, `audit_events` | moderation and admin trail; at most one open report per reporter and target, and one open appeal per member (partial unique indexes) |
| `rate_limit_hits` | one row per counted request, keyed by a keyed hash (never a raw IP or email) |
| `site_settings` | runtime configuration (no secrets); `updated_at` moves on every change |
| `suggestions` | retired feature, kept one release for rollbacks (docs/TASKS.md) |

`reactions`, `reports` and `moderation_actions` point at their target with `(target_type, target_id)` and no foreign
key, so a report can outlive a hard-deleted target (the admin view shows it as missing).

## Visibility and deletion

User content has `visibility ∈ {visible, hidden, deleted}`. Author deletion blanks the text (threads also lose
their title and slug) and keeps the row, so deleted replies render as a placeholder and quotes and numbering stay
coherent. Moderation hides content, which can be restored. Authors cannot see moderator-hidden content restored by
themselves; moderators cannot restore author-deleted content.

## Retention

`python -m app.cli prune` (hourly) deletes expired sessions and tokens, rate-limit hits older than 24 hours,
notifications older than 90 days, closed moderation records and audit events older than 12 months, read markers
that add nothing (erased threads, or covered by a later "mark channel as read"), never-verified accounts older than
7 days (in batches) and guestbook IP hashes older than 2 days. Each step commits on its own.

## Account deletion

`DELETE /api/v1/me/account` (password required) deletes sessions, tokens, badges, reactions, check-ins, daily
responses, signals (and other members' signals that name the user), subscriptions, bookmarks, read markers,
favourites in both directions, manifesto signature, profile, webring sites, pending archive and quote submissions,
open appeals, and guestbook entries written by or to the user. Decided appeals lose their text and filed reports
their note. Wall posts are erased; with `delete_content`, threads and replies too. Audit events that named the user
name their id instead. The `users` row is anonymized (`deleted_<n>`, no email or password) so remaining threads
show "Former Human" and moderation records keep their foreign keys. The username becomes available again. Backups
age out per the retention policy. `tests/test_schema.py` lists every column that references `users` and how export
and deletion handle it.
