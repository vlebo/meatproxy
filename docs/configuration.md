# Configuration reference

Every setting of the three apps, where it is read, and whether production needs it. How to run them:
[self-hosting guide](self-hosting.md).

Generate secrets with `openssl rand -hex 32` (one per setting; hex stays valid inside a database URL).

## Backend (`backend/`, FastAPI)

Read from the environment, or from a `.env` file in the working directory (names are case-insensitive), by
`backend/app/core/config.py`. Local runs: copy [backend/.env.example](../backend/.env.example) to `backend/.env`.

| Name | Required | Default | Purpose |
|---|---|---|---|
| `APP_ENV` | no | `production` | `production` or `development` (anything else refuses to start). Development: API docs at `/api/docs`, dev secrets accepted, `/api/v1/metrics` open. An `https://` `SITE_URL` always counts as production. |
| `SITE_URL` | production | `http://localhost:4321` | Public URL, used in emails. Must start with `https://` in production (session cookies get `Secure`). |
| `DATABASE_URL` | yes | dev database on `localhost:5432` | SQLAlchemy URL, `postgresql+psycopg://user:password@host:5432/db`. For a database on another host add `?sslmode=verify-full`. **Secret.** |
| `SESSION_SECRET` | production | dev placeholder | HMAC key for session tokens, IP hashes and rate-limit keys. 32+ characters; the backend refuses to start with the placeholder. **Secret.** In production it also needs 8+ distinct characters (a generated secret always has). |
| `CSRF_SECRET` | production | dev placeholder | HMAC key for CSRF tokens. Same rules, use a different value. **Secret.** |
| `SESSION_DAYS` | no | `30` | Idle session lifetime in days; renewed while the session is used. |
| `SESSION_MAX_DAYS` | no | `90` | Absolute session lifetime: a session (or a stolen cookie) ends this long after login, however much it is used. |
| `METRICS_TOKEN` | no | empty | Bearer token for `/api/v1/metrics` (`Authorization: Bearer …`). Empty: 404 in production, open in development. **Secret.** |
| `PWNED_CHECK` | no | `true` | Breached-password lookup at api.pwnedpasswords.com (k-anonymity: only 5 hash characters leave the server) on sign-up, reset and password change. `false` for installs without internet access. Outages fail open and are counted in `meatproxy_password_check_unavailable_total`. |
| `FORWARDED_ALLOW_IPS` | no | `10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,fc00::/7` (image `ENV`) | Peers trusted to set `X-Forwarded-For` (read by uvicorn). Narrow it to your proxy's network: any other host in these ranges could choose the client IP that rate limits use. |
| `DB_POOL_SIZE` | no | `5` | Database connections per backend process, plus as many again in bursts (see [sizing](self-hosting.md#sizing)). |
| `SMTP_HOST` | production | empty | Mail relay. Without it nobody can verify an address or reset a password, so production refuses to start. |
| `SMTP_PORT` | no | `587` | Mail relay port. |
| `SMTP_USERNAME` | no | empty | SMTP login. |
| `SMTP_PASSWORD` | no | empty | SMTP password. **Secret.** |
| `SMTP_FROM` | production (in practice) | `MeatProxy <noreply@meatproxy.space>` | From header. Set an address on your own domain, or SPF/DMARC will reject your mail. |
| `SMTP_STARTTLS` | no | `true` | STARTTLS with certificate verification. |
| `WEB_CONCURRENCY` | no | `1` | uvicorn worker processes (read by uvicorn, not by the app); about one per CPU core. |

Not settings, but good to know:

- Registration, guestbook and link rules are runtime settings in the database (admin page, Settings tab).
- The image's command trusts `X-Forwarded-For` from private-network peers only, so the reverse proxy must be the
  backend's only way in. Timeouts (graceful shutdown 8 s, pool wait 10 s, statement 15 s) are fixed.
- Outbound connections: the SMTP relay, and `https://api.pwnedpasswords.com/range/<5 hex chars>` when someone
  registers or changes a password (k-anonymity: only the first 5 characters of the password's SHA-1 leave the server;
  3 s timeout; if it is unreachable the check is skipped).

## Community frontend (`frontend/`, Astro SSR)

Local runs: copy [frontend/.env.example](../frontend/.env.example) to `frontend/.env`.

| Name | When | Required | Default | Purpose |
|---|---|---|---|---|
| `SITE_URL` | **build** (Docker build arg) | yes for your own domain | `https://meatproxy.space` | Canonical links, `og:url`, sitemap. Baked into the build; setting it at runtime changes nothing. |
| `INTERNAL_API_URL` | runtime | production | `http://localhost:8000` | Where server-side rendering reaches the backend, e.g. `http://backend:8000`. The dev server also proxies `/api` there. |
| `PUBLIC_CONTACT_EMAIL` | runtime | production | empty | Contact shown on `/privacy` and `/about`. Empty prints a placeholder on the privacy page. |
| `PUBLIC_GITHUB_URL` | runtime | no | the upstream MeatProxy repository | Source link in the footer and on `/about`. |
| `PUBLIC_HAAS_URL` | runtime | no | `/haas` | Link to the HaaS app, also used in `robots.txt` (rendered per request). |
| `PUBLIC_OPERATOR_NAME`, `PUBLIC_OPERATOR_ADDRESS`, `PUBLIC_OPERATOR_JURISDICTION` | runtime | **yes for a public site** | placeholder ("not configured") | Who runs the site: the data controller on `/privacy` and the operator and governing law on `/terms` (`src/data/operator.ts`). `astro build` warns when unset. |
| `PUBLIC_DATA_AUTHORITY`, `PUBLIC_DATA_AUTHORITY_URL` | runtime | yes for a public site | placeholder | The data protection authority named on `/privacy`. |
| `PUBLIC_HOSTING_PROVIDER`, `PUBLIC_MAIL_PROVIDER`, `PUBLIC_DATA_TRANSFERS` | runtime | yes for a public site | placeholder | Processors and international transfers listed on `/privacy`. |
| `HOST`, `PORT` | runtime | no | `0.0.0.0`, `4321` (image) | Bind address of the Node server. |
| `HAAS_DEV_URL` | dev only | no | `http://localhost:4330` | Where `astro dev` proxies `/haas`. |
| `E2E_BASE_URL`, `MAILPIT_URL` | tests | no | `http://localhost:4321`, `http://localhost:8025` | Playwright targets. |

## HaaS (`haas/`)

Also listed in [haas/README.md](../haas/README.md#environment-variables) and [haas/.env.example](../haas/.env.example).

| Name | When | Default | Purpose |
|---|---|---|---|
| `SITE_URL` | build | `https://meatproxy.space` | Canonical URLs, sitemap, Open Graph, URLs in the mock API. |
| `BASE_PATH` | build (and the image's healthcheck) | `/` | `/haas` when served next to the community app. |
| `PUBLIC_SITE_NAME` | build | `MeatProxy` | Brand name. |
| `PUBLIC_GITHUB_URL` | build | the upstream repository | Source link. |
| `HOST`, `PORT`, `NODE_ENV` | runtime | `0.0.0.0`, `4321`, `production` | Bind address. |
| `TRUST_PROXY` | runtime | `false` | `true` behind your own reverse proxy: rate limiting keys on `X-Forwarded-For`. |
| `PUBLISH_PORT` | `haas/docker-compose.yml` | `4321` | Host port, bound to 127.0.0.1. |

## Development stack (`infrastructure/compose.dev.yml`)

| Name | Default | Purpose |
|---|---|---|
| `DEV_BIND` | `127.0.0.1` | `0.0.0.0` exposes the dev frontend to your LAN (e.g. to test on a phone). |
| `SMTP_*` | Mailpit | Put a real relay in `infrastructure/.env` to send real mail from the dev stack. |
| `UV` (Makefile) | `uv` | The uv binary. |
