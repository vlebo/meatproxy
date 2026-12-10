# Human as a Service: open tasks

Only what is open. Done work is in git history.

- [ ] Slim the Docker image (about 480 MB): move build-only packages to devDependencies after checking what the
      server bundle imports.
- [ ] Console and API use different fictional id formats (`meat-a81f` vs `meat_8f92a`, both from the original
      design); the docs should explain it.

## Decisions

- `BASE_PATH` build setting (default `/`, `/haas` on the shared domain). Templates use `url()` from `src/lib/url.ts`;
  docs Markdown is rewritten by `src/lib/remark-base.mjs`; e2e tests use relative paths so the same suite runs in both
  modes. Needs `@astrojs/markdown-remark` (Astro 7's default Markdown engine no longer runs remark plugins).
- API URLs in `/api/v1` and the OpenAPI document come from `SITE_URL`, because Astro does not trust the request Host
  header.
- TypeScript pinned to 6.0.x: typescript-eslint does not yet support TS 7.
- Fonts are bundled from @fontsource packages (self-hosted, no external requests).
- Tailwind is used on marketing pages only; Starlight docs get a brand theme via customCss to avoid preflight
  conflicts.
- Small interactions (tabs, copy, theme, mobile nav, announcement) use tiny inline scripts; Vue islands are used for
  the real apps.
- Spot pricing says "up to 75% cheaper" so the copy matches the 0.25 price multiplier.
- Enterprise "custom pricing" uses an indicative $4,999/month in the calculator.
- Rate limiting is in-process (60/min per client for `/api/*`); `TRUST_PROXY=true` makes it key on X-Forwarded-For
  behind a reverse proxy.
- Product page content lives in `src/data/products.ts` (Astro's getStaticPaths cannot read frontmatter constants).
- Prettier skips `src/content/docs` (MDX formatting churn); ESLint, TypeScript and Prettier ignore the community app's
  folders (`frontend/`, `backend/`, `infrastructure/`, `docs/`).
