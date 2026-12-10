# MeatProxy backend

FastAPI community API. See [../docs/README.md](../docs/README.md); settings: [../docs/configuration.md](../docs/configuration.md).

With the dev stack running (`make -C infrastructure dev`, Postgres on `127.0.0.1:55432`):

```bash
cp .env.example .env   # APP_ENV=development and the dev database; without it the backend runs as production
uv sync --frozen
uv run alembic upgrade head && uv run python -m app.cli init
uv run uvicorn app.main:app --reload
uv run pytest          # uses the meatproxy_test database (make -C infrastructure test-backend creates it)
```

Operator commands (`python -m app.cli …`): `init`, `create-admin` (the first administrator), `prune` (hourly),
`seed-dev` (demo data, refuses to run in production). Production: [../docs/self-hosting.md](../docs/self-hosting.md).
