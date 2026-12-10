# Expansion plan (post-V1)

Principle: one account, many places to hang out. Ship one
feature at a time; anonymous and real-time features last, each only after its moderation design is written down.

## Decisions (agreed 2026-11-26)

1. **Anonymous = hidden from members, linked for moderators.** Only verified accounts post; each thread shows a
   per-thread pseudonym (`Anonymous Meat #7f3a`). Moderators can act on the account behind it.
2. **Live chat uses polling** (every few seconds) in its first version: no new infrastructure, enough for a small
   community. Postgres LISTEN/NOTIFY + SSE is the upgrade path. No Redis.
3. **Pre-approval** for quotes and confessions (short, likely to contain private details); report-based
   moderation for boards and chat.

## Phases

1. **Low risk, reuses what exists**
   - MeatQuotes: numbered quotes (`MEATQUOTE #000042`), pre-approved, reactions, report, random, RSS.
   - MeatStumble: "Take me somewhere weird" also draws quotes, old threads and wall posts.
   - Meatspace clubhouse: the left sidebar is Meatspace-only (Lobby, Discussions, Quotes, Search + Your meat) and
     appears on every Meatspace page, including threads; it grows as features land.
2. **MeatPages**: preset themes, palette colours, fonts, layouts and toggleable widgets stored as structured
   settings. No raw HTML/CSS. "Favourite humans" is a one-way list with no counts (no follower system).
3. **Anonymous areas**: MeatConfessions first (pilot), then MeatBoard with boards and threads that expire after
   24/48/72 h unless preserved (expiry runs in `python -m app.cli prune`).
4. **MeatWire**: a few rooms, expiring history, slow mode, mute/kick for moderators.

Status is tracked in [TASKS.md](TASKS.md).
