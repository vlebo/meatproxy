# Self-hosting

Build three images, run them behind a TLS reverse proxy with a Postgres database, and set the variables in
[configuration.md](configuration.md). meatproxy.space runs this way, configured outside this repository.

## Build the images

From a release tag (see the releases page), with your public URL baked in:

```bash
git clone https://github.com/vlebo/meatproxy.git && cd meatproxy && git checkout vX.Y.Z
docker build -t meatproxy-backend backend
docker build -t meatproxy-frontend --build-arg SITE_URL=https://example.org frontend
docker build -t meatproxy-haas --build-arg SITE_URL=https://example.org --build-arg BASE_PATH=/haas haas
```

`SITE_URL` (canonical links, sitemap) is fixed at build time: rebuild the frontend and HaaS after changing it.
Release images are also published to `ghcr.io/vlebo/meatproxy-<app>:<version>`, built for meatproxy.space's URL.

## Set these variables

Every setting is in [configuration.md](configuration.md). The ones production needs:

| App | Variables |
|---|---|
| backend | `APP_ENV=production`, `SITE_URL` (`https://`), `DATABASE_URL` (Postgres 17), `SESSION_SECRET` and `CSRF_SECRET` (`openssl rand -hex 32`), `SMTP_HOST`/`SMTP_PORT`/`SMTP_USERNAME`/`SMTP_PASSWORD`/`SMTP_FROM` |
| frontend | `SITE_URL`, `INTERNAL_API_URL` (the backend, e.g. `http://backend:8000`), the `PUBLIC_OPERATOR_*`/`PUBLIC_DATA_*`/`PUBLIC_*_PROVIDER` details shown on `/privacy` and `/terms` |
| haas | `TRUST_PROXY=true` |

In production the backend refuses to start with weak secrets, without SMTP or without an `https://` `SITE_URL`.

## Run

- **Before every backend start:** `alembic upgrade head && python -m app.cli init` in the backend image.
- **Every hour:** `python -m app.cli prune` in the backend image (expired sessions and tokens, unverified accounts,
  old moderation records: the privacy page promises these).
- **First admin:** `python -m app.cli create-admin` in the backend image (admins can only be created by admins).
- **Backups:** `pg_dump` the database regularly and copy the dumps off the server.

## The reverse proxy

Route `/api` to the backend (port 8000), `/haas` to HaaS (4321) and everything else to the frontend (4321). The proxy is
what makes the stack safe to expose, so it must:

- answer 404 for `/api/v1/metrics*`, `/api/docs*` and `/api/v1/openapi.json*`;
- set `X-Forwarded-For` to the real client address, replacing any incoming value (rate limits use it), and be the
  backend's only way in;
- limit request bodies (256 KB), add HSTS, `X-Frame-Options` and `Referrer-Policy`, and keep the frontend's own
  `Content-Security-Policy` header.
