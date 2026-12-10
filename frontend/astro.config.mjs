// @ts-check
import { defineConfig } from 'astro/config';
import node from '@astrojs/node';
import vue from '@astrojs/vue';
import { missingOperatorEnv } from './src/data/operator.ts';

const api = process.env.INTERNAL_API_URL || 'http://localhost:8000';
// Dev only: the HaaS app (haas/) running on its own port, mounted at /haas like in production.
const haas = process.env.HAAS_DEV_URL || 'http://localhost:4330';

export default defineConfig({
  site: process.env.SITE_URL || 'https://meatproxy.space',
  output: 'server', // community pages are server-rendered; static pages opt in with `prerender = true`
  adapter: node({ mode: 'standalone' }),
  integrations: [
    vue(),
    {
      name: 'operator-env-check',
      hooks: {
        'astro:build:done': ({ logger }) => {
          // Read at runtime by the legal pages; unset at build time usually means unset in production too.
          const missing = missingOperatorEnv();
          if (missing.length)
            logger.warn(
              `Not set: ${missing.join(', ')}. The privacy notice and terms show placeholders until they are set in the server's environment (see src/data/operator.ts).`,
            );
        },
      },
    },
  ],
  trailingSlash: 'ignore',
  // 302, not 301: browsers would remember a permanent redirect even if these become real pages later.
  redirects: {
    '/meat': { status: 302, destination: '/meat/directory' },
    '/settings': { status: 302, destination: '/settings/profile' },
  },
  devToolbar: { enabled: false },
  // No security.allowedDomains: Astro would then take clientAddress from X-Forwarded-For, which lib/api.ts forwards.
  security: {
    checkOrigin: false, // forms post JSON to FastAPI, which enforces CSRF itself
    // The community app's whole Content-Security-Policy, sent as a response header by the node adapter (Caddy sets a
    // CSP only for /haas). Hash-based scripts: only scripts Astro emitted can run, so an HTML-injection bug cannot
    // execute script. Styles keep 'unsafe-inline' (style="" attributes are used). Not active in `astro dev`.
    // tests/unit/csp.test.ts keeps the baseline directives from being dropped.
    csp: {
      styleDirective: { resources: ["'self'", "'unsafe-inline'"] },
      directives: [
        "default-src 'self'",
        "img-src 'self' data: blob:",
        "font-src 'self'",
        "connect-src 'self'",
        "frame-ancestors 'none'",
        "form-action 'self'",
        "base-uri 'self'",
        "object-src 'none'",
      ],
    },
  },
  // assetsInlineLimit 0: fonts stay real files (cacheable, and allowed by CSP font-src 'self'; data: URIs are blocked).
  vite: { build: { assetsInlineLimit: 0 }, server: { proxy: { '/api': api, '/haas': haas } } },
});
