# MeatProxy community, development and tests. Run as: make -C infrastructure <target>
# Reference production deployment: prod/compose.yml (docs/self-hosting.md).
BACKEND := ../backend
FRONTEND := ../frontend
DEV := docker compose -f compose.dev.yml
UV ?= uv

.PHONY: install dev dev-down build test test-backend test-frontend e2e lint format seed-dev

install:            ## install backend + frontend dependencies locally
	cd $(BACKEND) && $(UV) sync --frozen
	cd $(FRONTEND) && npm ci

dev:                ## full dev stack in docker (postgres, mailpit, backend, frontend, haas)
	mkdir -p $(FRONTEND)/node_modules  # else Docker creates the mountpoint as root, and host npm ci fails later
	$(DEV) up --build

dev-down:
	$(DEV) down

build:
	cd $(FRONTEND) && npm run build

test: test-backend test-frontend

test-backend:       ## needs `make dev` running (its postgres on 127.0.0.1:55432); creates meatproxy_test on first run
	$(DEV) exec -T postgres createdb -U meatproxy meatproxy_test 2>/dev/null || true
	cd $(BACKEND) && $(UV) run pytest -q

test-frontend:
	cd $(FRONTEND) && npm test && npx astro check

e2e:                ## needs the dev stack running
	cd $(FRONTEND) && npx playwright test

lint:
	cd $(BACKEND) && $(UV) run ruff check . && $(UV) run ruff format --check . && $(UV) run mypy app
	cd $(FRONTEND) && npx astro check

format:
	cd $(BACKEND) && $(UV) run ruff check --fix . && $(UV) run ruff format .

seed-dev:           ## DEMONSTRATION data into the dev database only
	$(DEV) exec backend uv run python -m app.cli seed-dev
