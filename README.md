<div align="center">

<a href="https://meatproxy.space"><img src="frontend/public/brand/og.png" alt="MeatProxy: The Internet. For humans. By humans." width="720"></a>

# MeatProxy

**The Biological Internet.** A small, independent corner of the web for carbon-based intelligence,
questionable decisions and organic nonsense.

[![community-ci](https://github.com/vlebo/meatproxy/actions/workflows/community-ci.yml/badge.svg)](https://github.com/vlebo/meatproxy/actions/workflows/community-ci.yml)
[![haas-ci](https://github.com/vlebo/meatproxy/actions/workflows/haas-ci.yml/badge.svg)](https://github.com/vlebo/meatproxy/actions/workflows/haas-ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-c75d42.svg)](LICENSE)

[**meatproxy.space**](https://meatproxy.space) · [Docs](docs/README.md) · [Contributing](.github/CONTRIBUTING.md) · [Security](docs/SECURITY.md)

</div>

---

No algorithms. No infinite feed. No trackers. No karma. Just people posting things, the way forums and guestbooks
used to work, with a sense of humour about being human in an Internet full of machines.

This repository holds **two apps** that share one domain:

<table>
<tr>
<td width="50%" valign="top">

### 🥩 The community

Forums, a wall, guestbooks, daily check-ins, personal pages and a toolbox of silly browser tools.
Real accounts, real moderation.

**Astro + Vue · FastAPI · PostgreSQL**

[`frontend/`](frontend/) · [`backend/`](backend/) · served at `/`

</td>
<td width="50%" valign="top">

### ☁️ Human as a Service

A fake cloud provider that rents out humans: marketing site, pricing calculator, simulated console,
in-browser terminal and a mock REST API. Pure satire, nothing is sold.

**Astro + Vue · mock API**

[`haas/`](haas/) · served at [`/haas`](https://meatproxy.space/haas)

</td>
</tr>
</table>

## What's inside the community

- **Meatspace:** channels and threads with safe Markdown, quotes, bookmarks and subscriptions.
- **The Wall:** short 500-character transmissions with replies.
- **Reactions without scores:** ten humorous kinds, at most three per post, and no karma anywhere.
- **MeatPages:** personal profiles with themes, fonts, layouts, a guestbook and a list of favourite humans.
- **Daily rituals:** a status check-in with real aggregates, a daily question, the Manifesto to sign.
- **Discovery:** a curated Human Archive, a webring, a member directory, RSS feeds.
- **MeatLab:** six tools that run entirely in your browser: meeting cost, a fake benchmark, a corporate-speak
  translator, a Human CAPTCHA and more.
- **Moderation built in:** reports, queues, warnings, restrictions, appeals, rate limits and an audit log.
- **Privacy by default:** no analytics, no third-party scripts, two strictly necessary cookies, data export and
  account deletion in settings.

The full list is in [docs/README.md](docs/README.md#features).

## Quick start

You need Docker. Everything else runs in containers.

```bash
git clone https://github.com/vlebo/meatproxy.git && cd meatproxy
make -C infrastructure dev          # Postgres, Mailpit, backend (hot reload), frontend, HaaS
```

| Open | What |
| --- | --- |
| http://localhost:4321 | The site. Join, and the verification email arrives in Mailpit. |
| http://localhost:8025 | Mailpit, the local inbox for all outgoing email |
| http://localhost:8000/api/docs | API docs (development only) |

Optional: `make -C infrastructure seed-dev` fills the dev database with clearly labelled demo content.

HaaS also runs on its own: `cd haas && docker compose up -d --build`, then open http://localhost:4321.

## Tests

The test targets run on the host: they need [uv](https://docs.astral.sh/uv/) and Node 24 (see [docs/README.md](docs/README.md)).

```bash
make -C infrastructure test-backend    # pytest against the dev stack's Postgres (make dev must be running)
make -C infrastructure test-frontend   # vitest + astro check
make -C infrastructure e2e             # Playwright, with the dev stack running (npx playwright install chromium once)
make -C infrastructure lint            # ruff, mypy, astro check
```

CI runs all of these, plus HaaS's own lint, unit and end-to-end tests, on pushes to `main` and on pull requests.

## Production

[meatproxy.space](https://meatproxy.space) runs on one small server: Caddy in front, Postgres on an internal network,
images built from the Dockerfiles in this repo. To run your own, see the [self-hosting guide](docs/self-hosting.md); every setting is in
[docs/configuration.md](docs/configuration.md). Releases and published images:
[docs/RELEASING.md](docs/RELEASING.md). Unless `APP_ENV=development` is set, the backend refuses to start with weak
secrets, without email delivery or without HTTPS.

## Repository layout

```
backend/         FastAPI, SQLAlchemy 2, Alembic: auth, community, moderation, feeds
frontend/        Astro (server-rendered) with Vue islands: pages, MeatLab, design system
haas/            Human as a Service, a separate Astro app with its own README
infrastructure/  The development stack, the Makefile for dev and tests, and a reference production deployment (prod/)
docs/            Architecture, data model, moderation, self-hosting, configuration, releasing, decision records
```

## Learn more

- [Architecture](docs/architecture.md): how requests flow, authentication, CSRF, rate limits and headers
- [Self-hosting](docs/self-hosting.md), [configuration](docs/configuration.md) and [releasing](docs/RELEASING.md)
- [Data model](docs/data-model.md) and [decision records](docs/decisions/)
- [Moderation](docs/moderation.md) and [community guidelines](docs/COMMUNITY.md)

## Contributing

New daily questions, corporate-speak translations, CAPTCHA questions, 88×31 buttons, accessibility fixes and bug
fixes are all welcome. Many contributions need no application code. Start with the
[contributing guide](.github/CONTRIBUTING.md).

Found a security problem? Please report it privately, see [SECURITY.md](docs/SECURITY.md).

## License

[MIT](LICENSE). Made by humans, for humans. No actual humans were provisioned in the making of HaaS.
