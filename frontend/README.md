# MeatProxy frontend

Astro SSR + Vue islands. See [../docs/README.md](../docs/README.md).

```bash
npm ci
npx astro dev            # proxies /api to INTERNAL_API_URL (default http://localhost:8000)
npm test                 # vitest
npm run lint && npm run format:check
npx playwright install chromium   # once
npx playwright test      # needs the dev stack running (backend + Mailpit)
node scripts/build-assets.mjs http://localhost:4321   # regenerate og.png and button PNGs
```

## Configuration and deployment

Runtime settings (server environment, read per request): `INTERNAL_API_URL`, `PUBLIC_CONTACT_EMAIL`, `PUBLIC_HAAS_URL`,
`PUBLIC_GITHUB_URL`, and the operator identity shown in the privacy notice and terms (`PUBLIC_OPERATOR_*`,
`PUBLIC_DATA_*`, `PUBLIC_HOSTING_PROVIDER`, `PUBLIC_MAIL_PROVIDER`; see `src/data/operator.ts`). A fork or self-hosted
instance must set its own: unset values show as "not configured", and `astro build` warns about them. `SITE_URL` is
build-time (`--build-arg SITE_URL=...`). Full list: [../docs/configuration.md](../docs/configuration.md); a template
for local runs: [.env.example](.env.example); production: [../docs/self-hosting.md](../docs/self-hosting.md).
