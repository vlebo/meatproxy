# Architecture

Modular monolith: one FastAPI service, one Astro server, one PostgreSQL database, Caddy in front.

```text
Browser ──► Caddy (TLS, headers, body limit)
              ├── /api/*  ──► FastAPI (backend:8000) ──► PostgreSQL (private network)
              ├── /haas*  ──► HaaS app (separate, optional)
              └── *       ──► Astro SSR (frontend:4321) ──(internal HTTP, forwards cookies)──► FastAPI
```

## Boundaries

- **Backend owns all data and every rule.** Authorization, validation, rate limits, CSRF and visibility are
  enforced server-side. The frontend hiding a button is never the security boundary.
- **Frontend renders.** Astro pages call the API server-side (`src/lib/api.ts`), forwarding the visitor's cookie
  header, so community pages are fully server-rendered and readable without JavaScript.
- **Browser writes go straight to `/api/v1` (same origin)** via a small progressive-enhancement script
  (`src/lib/enhance.ts`): `<form data-api="/wall" data-method="POST">` submits JSON with the CSRF header.
  Vue islands are used only for genuinely interactive things: the MeatLab tools, avatar builder, ID cards.
- **MeatLab runs entirely in the browser.** Signed-in use only pings `/me/lab-events` with the tool name to award a
  badge; inputs never leave the page.

## Authentication

- Argon2id password hashes (`argon2-cffi` defaults), rehash on login when parameters change. Each hash takes 64 MiB,
  so at most two run at once per worker (`core/security.py`). A request that waits 5 s for a slot gets 503 +
  `Retry-After`, and callers end their DB transaction before hashing so a waiting thread never pins a pooled connection.
  Without the bound, 30 parallel logins OOM-killed both workers of a 768 MiB container.
- Opaque 256-bit session tokens in an `HttpOnly; SameSite=Lax; Secure` cookie (`mp_session`). Only an HMAC of the
  token is stored (`sessions.token_hash`), so a database leak does not leak live sessions.
- Sessions expire after `SESSION_DAYS` (30) without use and are renewed while in use, but never last more than
  `SESSION_MAX_DAYS` (90) after login, so a stolen cookie cannot be kept alive by using it. Login rotates (deletes the
  previous browser session); password reset revokes all sessions; password change revokes all others; users can list
  and revoke sessions.
- CSRF: signed double-submit token. `GET /api/v1/auth/csrf` sets `mp_csrf` (readable, `SameSite=Strict`, HMAC-signed);
  every non-GET `/api/v1` request must echo it in `X-CSRF-Token`. Enforced in middleware for all routes.
- Verification and reset tokens: random, HMAC-hashed at rest, expiring (48h / 1h), single use, one live token per purpose.
- Enumeration: forgot-password always returns 202, login failures are identical for unknown user and wrong password
  (dummy hash keeps timing similar), and an email change answers the same either way. Registration is the exception:
  an existing email gets the same 201 body and the owner is mailed, but only a real sign-up is signed in (gets session
  cookies), so a caller can tell. That is the price of signing new members straight in; it is limited to 3 tries per
  address and 5 per IP per hour, and every probe mails the address owner. Closing it means verifying before the first
  sign-in.
- Rate limits: login per IP (30 / 15 min), per identifier and IP (10 / 15 min) and per identifier across all IPs
  (200 / hour); registration per IP, reset/resend per address, posting per account. Trade-off of the account-wide
  cap: a stranger who burns it locks the owner out of *logging in* for up to an hour. Browsers that are already signed
  in keep working, and a successful password reset clears the cap, so the owner always has a way back in.
- Per-IP limits key on the address uvicorn takes from `X-Forwarded-For`, which only peers in `FORWARDED_ALLOW_IPS`
  may set. The image default is every private range (works on any Docker network), so any host that reaches the
  backend from a private address can choose its IP. Narrow it to the reverse proxy and frontend addresses, never
  publish the backend port, and make the proxy overwrite (not append to) `X-Forwarded-For`.

## Content safety

Markdown is rendered server-side with `markdown-it-py` (`html=False`, images disabled) and then sanitized by
`nh3` with an allow-list of tags and `http/https/mailto` URL schemes; links get `rel="nofollow ugc noopener noreferrer"`.
All other user text is rendered by Astro, which escapes it. URLs submitted in profiles/guestbooks/webring are parsed
and restricted to http(s). The backend never fetches user-submitted URLs (no SSRF surface). Webring redirects
resolve only to stored, approved URLs.

## Observability

Structured one-line logs with request id, method, **path only** (no query strings: they may carry tokens), status
and duration. `X-Request-ID` echoed. `/api/v1/health/live`, `/api/v1/health/ready` (503 if the DB is unreachable or its schema is behind the image's migrations). Prometheus text
metrics at `/api/v1/metrics`: DB pool connections checked out, moderation queue sizes, and counters to alert on
when they rise (`meatproxy_rate_limited_total`, `meatproxy_mail_failures_total`: a mail given up on, after
4 tries over about 2.5 minutes, or after 1 try when the mail server refuses it for good; dropped because 500 mails were already queued; or still
queued when the process stopped, since the queue is in memory; `meatproxy_password_check_unavailable_total`: a
breached-password lookup that failed open, so the password was allowed; set `PWNED_CHECK=false` on installs without
internet access). The scraper sends
`Authorization: Bearer $METRICS_TOKEN`; with no token set the endpoint is 404 in production (open in development).
The hosted setup also blocks it at Caddy; scrape it on the internal network. Request rate, errors and latency come from Caddy's
metrics: the backend runs several worker processes, and per-process request counters would each show a fraction.

## Database sessions and the threadpool

Endpoints are sync and run in AnyIO's worker threads (40 per process); each process's pool has up to 2 x `DB_POOL_SIZE` (10 by default) connections. Every route uses
`app.api.route.DBRoute`, which closes the request's session **inside the worker thread** when the endpoint returns, and
the user-lookup dependency commits right after reading. A connection is therefore never held by a request that is
waiting for a thread. Without this, a burst of requests deadlocked permanently: all threads waited for connections
while all connections belonged to finished requests waiting for a thread to finish their response (found under load
on 2026-11-26). Safety nets: pool wait 10s then 503 + `Retry-After`; Postgres kills sessions idle in a transaction
for 30s and statements over 15s (both, like an unreachable DB, answer 503 + `Retry-After`, logged in one line); the request middleware is plain ASGI (client disconnects never cancel a request);
the Docker health check uses `/health/ready` (touches the DB). `kill -USR1 <pid>` dumps all thread stacks.

## Known architectural shortcuts

- Rate limits live in Postgres (`rate_limit_hits`, advisory-locked per key), so the backend runs several worker
  processes (uvicorn's `WEB_CONCURRENCY`, default 1; the production compose sets it from `BACKEND_WORKERS`, default 2). The counters in `/api/v1/metrics` are per process (each scrape hits one
  worker), so read them only as "went up". Old `rate_limit_hits` rows are deleted by the hourly `app.cli prune`.
- The CSP is Astro's hash-based policy (`astro.config.mjs`): only scripts Astro emitted run; styles keep
  `'unsafe-inline'` for `style=""` attributes. There are no third-party origins.
