# Moderation

Roles: anonymous, member (unverified), member (verified), moderator ("Meatkeeper"), administrator ("Network Operator").
Unverified members can configure their profile but cannot post, react or sign. All checks are server-side
(`app/auth/deps.py`, `app/services/community.py::require_can_post`).

## Reporting

Any verified member can report threads, replies, transmissions, profiles, guestbook entries, archive entries,
webring sites and daily answers (categories: spam, harassment, hate, threat, personal info, illegal, impersonation,
malicious link, other). Reporters are never shown to anyone but staff. Duplicate open reports by the same person are
collapsed.

## Queues (`/admin`)

Reports · guestbook (anonymous entries are always pre-moderated; members' can be via setting) · archive · webring ·
quotes · appeals (admin only).

## Actions

`POST /api/v1/admin/moderation/actions` with one of: approve, reject, hide, restore, lock, unlock, pin, unpin, move,
warn, restrict (N days), suspend (N days or indefinite; revokes sessions), unsuspend, escalate, resolve_report,
dismiss_report, uphold_appeal, overturn_appeal.

- A **reason is required** for hide, reject, warn, restrict, suspend, lock, move and for upholding an appeal
  (optional when overturning one).
- Moderators cannot act on staff accounts or themselves; only admins decide appeals and change roles.
- Moderators **cannot edit** user content. They hide it (restorable) or leave it.
- Hiding a thread also freezes its replies: authors can't edit them and nobody can react to them. **Disabling a
  channel** (admin, `/admin?tab=channels`) closes all of its threads to members, including direct links, replies,
  reactions and bookmarks lists. Staff still see everything, so a channel can be reviewed before re-enabling it.
- Every action is appended to `moderation_actions` (who, what, target, reason, linked report). Admin actions such as
  role changes, channel and setting changes, and account deletions go to `audit_events`.
- Affected members get a signal for warnings, restrictions and hidden content.

## Spam controls

Per-account hourly limits (configurable), per-IP limits on auth, guestbook and search (30/min), honeypot field and minimum fill time on
guestbook forms, duplicate guestbook detection, link limits per post, no links for accounts younger than
`new_account_link_days`, configurable blocked regex patterns (at most 50, each ≤ 200 characters; all patterns together get 0.2 s per
post, so a slow one such as `(a+)+` is skipped and logged instead of hanging posting), request body limits (128 KB API, 256 KB at Caddy).
No fingerprinting.

## Appeals

Members request review from Settings → Security. One open appeal at a time. Admins overturn (restores the account) or
uphold. Upholding needs a written decision; overturning may add one. The outcome (and the decision text, if any) is
sent to the member and recorded.
