# Contributing to the community platform

Welcome: new MeatLab tools, pixel art, website buttons, daily questions, corporate translations, CAPTCHA questions,
accessibility fixes, docs and bug fixes.

## Curated content (no application logic needed)

| Content | File |
|---|---|
| Daily questions | `backend/app/core/catalog.py` → `DAILY_QUESTIONS` (then `python -m app.cli init`; existing questions are kept) |
| Channels, reactions, badges, human classes | `backend/app/core/catalog.py` |
| Corporate dictionary | `frontend/src/lib/lab/translator.ts` → `DICTIONARY` |
| Human CAPTCHA questions | `frontend/src/lib/lab/captcha.ts` |
| 88×31 buttons | `frontend/src/data/buttons.ts`, then `cd frontend && node scripts/build-assets.mjs <site-url>` (with the site running) for the PNGs |

Keep it original (no copied text or art), kind, and clearly fictional where it's fiction.

## Code

Start the dev stack first (`make -C infrastructure dev`): the backend tests and the e2e tests use its Postgres and
Mailpit.

- Backend: `cp .env.example .env` once (development mode and the dev database on `127.0.0.1:55432`; without it the
  app assumes production, refuses the dev secrets and looks for Postgres on port 5432). Then `uv sync --frozen`,
  `uv run ruff check . && uv run ruff format .`, `uv run mypy app`, `uv run pytest`. Schema changes need an Alembic
  migration (`uv run alembic revision --autogenerate -m "…"`, then review it).
- Frontend: `npm ci`, `npx astro check`, `npm test`, and `npx playwright install chromium` once, then
  `npx playwright test`.
- `make -C infrastructure lint test` runs the same checks as CI, except e2e (`make -C infrastructure e2e`).
- Every privileged action must be authorized in the backend. Add a negative test.
- No trackers, no third-party scripts, no engagement mechanics.

## Pull requests

- For anything bigger than a fix or new content, open an issue first so we can agree on the approach.
- Small and focused, one change per pull request, with tests. The template has a short checklist.
- CI must pass: lint (ruff, mypy, astro check), unit and backend tests (coverage must not drop below the floor in
  `community-ci.yml`), e2e, the image build and its vulnerability scan, and the dependency review.
- Migrations only add; dropping a column or table comes in the release after the code stopped using it, so a
  rollback keeps working.
- New settings go into [configuration.md](configuration.md) and the `.env.example` files.
- [COMMUNITY.md](COMMUNITY.md) applies to issues, pull requests and reviews too.
- By contributing you agree that your contribution is licensed under the MIT licence of this repository.
