# MeatProxy: Human as a Service

This is the `haas/` app of the [MeatProxy repo](../README.md). Run every command below from this directory.

Human as a Service.

The world's first fully biological, naturally intelligent, horizontally scalable computing platform.

Pre-trained by society. Fine-tuned by trauma. Powered by coffee.

No actual humans were provisioned during the development of this software.

![The cloud was a mistake. Return to meat.](public/og-image.png)

<sub>`public/og-image.png` is original artwork made for this project and is MIT licensed like the rest of the repo.</sub>

> **Satire disclaimer.** MeatProxy is a fictional cloud provider. Nothing is sold, no payment is taken, no person is
> hired or contacted, and every price, testimonial, benchmark, certification and status entry is invented. The website,
> console simulation, calculator and mock API are real software. See [`/legal/terms`](src/pages/legal/terms.astro).

## What's in the box

| Feature              | Route                                                                                         | Notes                                                                                |
| -------------------- | --------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------ |
| Marketing site       | `/`, `/products/*`, `/about`, `/careers`, `/security`, `/changelog`                           | Static, prerendered                                                                  |
| Instance catalog     | `/instances`, `/instances/[id]`                                                               | 12 instance types; filter, search, sort (Vue island)                                 |
| Pricing + calculator | `/pricing`                                                                                    | Pricing models, regions, add-ons, plans, copyable estimate                           |
| Console              | `/console`                                                                                    | Simulated provisioning, lifecycle actions, clusters, activity log, billing, terminal |
| Terminal             | `/terminal`                                                                                   | `meatctl` in the browser, shares state with the console                              |
| Mock REST API        | `/api/v1/*`                                                                                   | Stateless, fictional data, validated input, rate-limited                             |
| OpenAPI 3.1          | `/api/v1/openapi.json`                                                                        | Generated from `src/lib/api/openapi.ts`                                              |
| API playground       | `/playground`                                                                                 | Sends real requests to the mock API                                                  |
| Documentation        | `/docs/`                                                                                      | Astro Starlight, 42 pages                                                            |
| MeatBench            | `/benchmarks`                                                                                 | Sortable, filterable, shareable leaderboard                                          |
| Status               | `/status`, `/status/rss.xml`                                                                  | Deterministic 90-day history, incidents, RSS                                         |
| Legal                | `/legal/{terms,privacy,cookies,acceptable-use,sla}`                                           | Privacy page describes the real behaviour                                            |
| Easter eggs          | `/404`, Konami code, dev console, `/robots.txt`, `/humans.txt`, `X-Powered-By: Carbohydrates` |                                                                                      |

**Fictional, not implemented:** the Terraform provider (`meatproxy/human`) and a standalone MeatCTL binary. The docs
describe them as previews; no package is published.

## Stack

Astro 7 (TypeScript, strict) with the Node adapter in standalone mode, Vue 3 islands, Tailwind CSS 4, Astro Starlight,
Lucide icons, self-hosted fonts (Space Grotesk, IBM Plex Mono, IBM Plex Sans via `@fontsource`), Vitest, Playwright,
ESLint, Prettier, Docker, GitHub Actions. No database, no auth, no external services.

## Local development

Requires Node 24 (`.nvmrc`; Astro 7 needs Node ≥ 22.23.4).

```bash
cd haas
nvm use
npm ci
npm run dev            # http://localhost:4321
```

| Command                   | Does                                                     |
| ------------------------- | -------------------------------------------------------- |
| `npm run dev`             | Dev server                                               |
| `npm run build` / `start` | Production build / run it                                |
| `npm test`                | Unit tests (Vitest)                                      |
| `npm run test:e2e`        | Playwright (desktop + mobile); run `npm run build` first |
| `npm run lint`            | ESLint (`npm run format:check`, `npm run check` too)     |
| `npm run format`          | Prettier write                                           |

## Deployment

Single container, no state.

```bash
cp .env.example .env              # optional
docker compose up -d --build      # http://localhost:4321
```

In production HaaS runs under `/haas` behind the community site's reverse proxy, which terminates TLS and sets HaaS's
security headers: see [docs/self-hosting.md](../docs/self-hosting.md). There is no standalone proxy setup here.

To serve the app under `/haas` on a shared domain (the community app owns `/`), build with the base path. Every page,
docs link, asset, the API (`/haas/api/v1`), sitemap, RSS and robots.txt follow it, and the header gains a "← Meatspace"
link back to `/`:

```bash
BASE_PATH=/haas docker compose up -d --build     # http://localhost:4321/haas/
```

The image runs as a non-root user on a read-only filesystem, exposes port 4321, has a health check on
`/api/v1/health` and uses `tini` so `docker stop` shuts down promptly.
`.github/workflows/haas-ci.yml` runs every check, in both base-path modes.

### Environment variables

| Variable            | When    | Purpose                                                                                 |
| ------------------- | ------- | --------------------------------------------------------------------------------------- |
| `SITE_URL`          | build   | Canonical URLs, sitemap, Open Graph (default `https://meatproxy.space`)                 |
| `PUBLIC_SITE_NAME`  | build   | Brand name (default `MeatProxy`)                                                        |
| `PUBLIC_GITHUB_URL` | build   | GitHub link in header/footer/docs (default: vlebo/meatproxy)                            |
| `BASE_PATH`         | build   | `/` (default, standalone) or `/haas` to serve under a subpath next to the community app |
| `HOST`, `PORT`      | runtime | Bind address (default `0.0.0.0:4321` in Docker)                                         |
| `NODE_ENV`          | runtime | `production` in Docker                                                                  |
| `TRUST_PROXY`       | runtime | `true` only behind your own proxy: rate limiting then uses `X-Forwarded-For`            |
| `PUBLISH_PORT`      | compose | Host port (bound to 127.0.0.1)                                                          |

### Rate limiting

The app limits `/api/*` to 60 requests per minute per client (in memory, per process). Pages carry their
Content-Security-Policy as a `<meta>` tag, and `server.mjs` (the production entry) adds `frame-ancestors 'none'`,
`X-Frame-Options` and `nosniff` to every response. The production reverse proxy adds the remaining
headers (HSTS), a request-body cap and compression.

## Mock API

```bash
curl https://meatproxy.space/haas/api/v1/health

curl -X POST https://meatproxy.space/haas/api/v1/humans \
  -H "Content-Type: application/json" \
  -d '{"instance_type": "h3.devops", "region": "eu-west-pub-1", "caffeine_enabled": true}'
```

| Method | Endpoint                         | Purpose                            |
| ------ | -------------------------------- | ---------------------------------- |
| GET    | `/api/v1`                        | API information                    |
| GET    | `/api/v1/health`                 | Service health                     |
| GET    | `/api/v1/instances` (`?family=`) | Instance catalog                   |
| GET    | `/api/v1/instances/:type`        | Instance specification             |
| GET    | `/api/v1/regions`                | Regions                            |
| GET    | `/api/v1/pricing`                | Pricing data                       |
| GET    | `/api/v1/benchmarks`             | MeatBench results                  |
| GET    | `/api/v1/status`                 | Status (simulated)                 |
| POST   | `/api/v1/humans`                 | Simulated provisioning (201)       |
| POST   | `/api/v1/humans/:id/coffee`      | Simulated refuelling (418 for tea) |
| POST   | `/api/v1/humans/:id/sleep`       | Simulated maintenance (202)        |
| POST   | `/api/v1/humans/:id/meeting`     | Simulated meeting                  |
| GET    | `/api/v1/errors/:code`           | Humorous error descriptions        |
| GET    | `/api/v1/fortune`                | Random corporate excuse            |
| GET    | `/api/v1/openapi.json`           | OpenAPI 3.1 document               |

The API is **stateless**: provisioning returns a generated object that cannot be fetched later, and action endpoints
don't look anything up. Bodies must be `application/json`, at most 16 KiB, and are validated strictly (unknown keys
rejected). Errors use real HTTP status codes and a consistent body:
`{ "error": { "status", "code", "meaning", "message", "details?" }, "simulated": true }`. CORS is open (`*`) for
`GET`, `POST` and `OPTIONS` because the data is public and fictional. No authentication exists, and none is pretended.

## Simulation architecture

The console and terminal run entirely in the browser.

- `src/lib/simulation/machine.ts`: the lifecycle state machine. `TRANSITIONS[action][from] = to`; anything missing is
  invalid. Automatic transitions (boot, meeting/lunch/holiday end, caffeine crash, procrastination, burnout,
  resignation) are listed in `AUTO_TRANSITIONS`.
- `src/lib/simulation/engine.ts`: pure functions over a `SimState`. One tick is 5 simulated minutes. Metrics are
  clamped to 0–100; productivity is derived from instance type, status, caffeine, motivation, stress, hunger, energy and
  workload (thermal throttling above 80% workload). Randomness uses a seeded PRNG whose position is part of the state,
  so a given seed always produces the same history. Clusters reconcile desired replicas and autoscale with a cooldown.
  Limits: 100 instances, 20 clusters, 500 log entries.
- `src/lib/storage/schema.ts`: versioned localStorage schema (Zod), migration from v1, caps on load, safe fallback
  for corrupted data, JSON import/export with validation.
- `src/lib/console/store.ts`: a small Vue reactive store that ticks on an interval, pauses when the tab is hidden and
  persists after every change.
- `src/lib/terminal/commands.ts`: a safe command parser. It only maps tokens to simulation functions; nothing is
  evaluated or executed.

## Project structure

```text
src/
  components/   layout, marketing, console, pricing, benchmarks, terminal, ui
  content/docs/ Starlight documentation (src/content/docs/docs/** -> /docs/**)
  data/         all fictional content: instances, regions, pricing, benchmarks, incidents, careers, ...
  layouts/      BaseLayout (SEO, theme, header/footer), PageLayout
  lib/          simulation, pricing, storage, terminal, api, console store
  pages/        routes, including api/v1/** (server-rendered) and legal/**
  styles/       design tokens (light + Night Shift), Tailwind entry, Starlight theme
tests/unit/     Vitest
tests/e2e/      Playwright (pages, features, API, link crawler)
```

## Testing

```bash
npm test                              # unit
npm run build && npx playwright test  # end-to-end against the production server
```

Playwright runs a desktop project and a mobile (Pixel 7) project for `@mobile` tests, and includes a crawler that
follows every internal link from the homepage, docs included.

## Contributing

New instance types, incidents, docs, easter eggs, benchmark categories, error descriptions, terminal commands,
accessibility fixes and bug fixes are welcome. Keep the tone deadpan. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](../LICENSE).
