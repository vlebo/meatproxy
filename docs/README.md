# MeatProxy

The Biological Internet.

A small, independent corner of the Internet for carbon-based intelligence, questionable decisions and organic nonsense.

No algorithms. No artificial friendships. No unnecessary optimization.

Just meat being meat.

---

This is the **community platform** (Meatspace, the Wall, MeatLab, profiles, moderation). The fictional
**Human as a Service** app lives in `haas/` and is developed separately; in production the reverse proxy routes
`/haas*` to it.

| Folder | What |
|---|---|
| `backend/` | FastAPI + SQLAlchemy 2 + Alembic + PostgreSQL. Auth, community, moderation, RSS. |
| `frontend/` | Astro (server-rendered) + Vue islands. All pages, MeatLab, design system, assets. |
| `infrastructure/` | The development stack (Docker Compose), the Makefile for dev and tests, and the reference production deployment (`prod/`). |
| `docs/` | This documentation, ADRs, task list. |

## Features

- **Identity:** registration (18+), email verification, login/logout, password reset, server-side sessions, session list and revocation, Meat IDs (`meat_000042`), deterministic pixel avatars, downloadable Meat ID cards (PNG/SVG, 5 themes), privacy controls, data export, account deletion.
- **Community:** Meatspace channels and threads (safe Markdown, quotes, edit/delete, bookmarks, subscriptions), reactions (10 humorous kinds, max 3 per item, no karma), the Wall (500-char transmissions with replies), site and personal guestbooks, daily check-ins with real aggregates and a private option, daily questions with archive, manifesto signatures, PostgreSQL full-text search, signals (in-app notifications), firmware badges.
- **Moderation:** reports, moderator dashboard, guestbook/archive/webring/quote queues, hide/restore, lock/pin/move, warn/restrict/suspend, escalation, appeals (admin-decided), append-only moderation history, audit log, rate limits, honeypot + timing checks, link limits, new-account link restrictions, configurable blocked patterns.
- **Discovery:** Human Archive (curated, approval-based), webring with safe next/previous/random redirects and embed snippet, member directory with random human, "Take me somewhere weird", RSS feeds, XML + human sitemaps.
- **MeatLab:** six tools, no registration, no network calls for inputs: Meeting Cost, MeatBench, Corporate Translator, AI Replacement (fiction), Human Uptime, Human CAPTCHA. Copy / PNG / link / native share.
- **Brand:** original SVG logo set, OG image, 15 original 88×31 buttons (SVG + PNG + embed HTML + generator), Day/Night Shift + system, CRT mode (Konami code), easter eggs (`/secret`, `/grass`, `/coffee`, `/void`, `/monday`, console message, `humans.txt`).

## Quick start (development)

Requirements: Docker, or locally Python 3.12+ with [uv](https://docs.astral.sh/uv/) and Node 24.

```bash
make -C infrastructure dev           # postgres, mailpit, backend (reload), frontend (astro dev)
open http://localhost:4321           # site
open http://localhost:8025           # Mailpit: verification and reset emails land here
open http://localhost:8000/api/docs  # OpenAPI (development only)
make -C infrastructure seed-dev      # optional: clearly labelled [DEMO] data, refuses to run in production
```

Without Docker for the apps:

```bash
export APP_ENV=development DATABASE_URL=postgresql+psycopg://meatproxy:meatproxy@127.0.0.1:55432/meatproxy
cd backend && uv sync --frozen && uv run alembic upgrade head && uv run python -m app.cli init && uv run uvicorn app.main:app --reload
cd frontend && npm ci && npx astro dev      # in a second terminal, from the repo root; proxies /api to :8000
```

## Tests

```bash
make -C infrastructure test-backend   # pytest against the dev stack's Postgres (meatproxy_test on 127.0.0.1:55432)
make -C infrastructure test-frontend  # vitest + astro check
make -C infrastructure e2e            # Playwright; needs the dev stack + Mailpit running
```

## Production

[self-hosting.md](self-hosting.md): build the images, set the variables, run migrations, the hourly
`python -m app.cli prune` and the first admin (`python -m app.cli create-admin`), and what the reverse proxy must do.
Every setting is in [configuration.md](configuration.md). The production setup of meatproxy.space itself is kept
outside this repository.

**Email delivery (SMTP) must be configured in production**, or nobody can verify or reset passwords.

## More

[architecture](architecture.md) · [data model](data-model.md) · [moderation](moderation.md) · [community](COMMUNITY.md) ·
[contributing](CONTRIBUTING-community.md) · [self-hosting](self-hosting.md) · [configuration](configuration.md) ·
[releasing](RELEASING.md) · [security](SECURITY.md) · [tasks](TASKS.md) · [decisions](decisions/)

Licence: MIT (same as the repository).
