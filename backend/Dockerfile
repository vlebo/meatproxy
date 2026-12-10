# syntax=docker/dockerfile:1
# Base images are pinned by digest (same build every day); Dependabot proposes digest bumps as tested PRs.
FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7 AS build
# uv: same version as CI (community-ci.yml setup-uv version): move both together.
COPY --from=ghcr.io/astral-sh/uv:0.9.30@sha256:538e0b39736e7feae937a65983e49d2ab75e1559d35041f9878b7b7e51de91e4 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7 AS runtime
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PATH="/app/.venv/bin:$PATH"
# Debian security fixes newer than the base image, and no pip: the app never installs at runtime, and pip's vendored
# libraries (urllib3, msgpack, …) are what image scans flag.
RUN apt-get update && apt-get -y upgrade && rm -rf /var/lib/apt/lists/* \
  && python -m pip uninstall -y pip && useradd --system --uid 10001 --home /app meat
WORKDIR /app
COPY --from=build /app/.venv /app/.venv
# Owned by root: the app can read its code but not change it.
COPY app ./app
COPY alembic ./alembic
COPY alembic.ini THIRD_PARTY_NOTICES ./
USER meat
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health/ready', timeout=4).status==200 else 1)"
# Worker processes: WEB_CONCURRENCY, set in the hosting compose file (uvicorn reads it). Rate limits live in Postgres,
# so any number is correct. Each worker opens up to 2 x DB_POOL_SIZE database connections (docs/README.md).
# Graceful shutdown 8 s: fits inside Docker's default 10 s stop wait, so running requests finish before the kill.
# Peers allowed to set X-Forwarded-For (uvicorn reads this variable and the header from the right, skipping them).
# The default trusts every private range, so any container or LAN host that reaches port 8000 can pick its rate-limit
# identity: narrow it to the reverse proxy's and frontend's addresses (or their subnet). Too narrow, and every visitor
# looks like the proxy (one shared limit).
ENV FORWARDED_ALLOW_IPS=10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,fc00::/7
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--timeout-graceful-shutdown", "8", "--no-access-log"]
