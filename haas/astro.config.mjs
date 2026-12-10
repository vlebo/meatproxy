// @ts-check
import { defineConfig } from 'astro/config';
import node from '@astrojs/node';
import vue from '@astrojs/vue';
import sitemap from '@astrojs/sitemap';
import starlight from '@astrojs/starlight';
import tailwindcss from '@tailwindcss/vite';
import { unified } from '@astrojs/markdown-remark';
import { docsSidebar } from './src/data/docs-sidebar.mjs';
import { remarkBase } from './src/lib/remark-base.mjs';

const site = process.env.SITE_URL || 'https://meatproxy.space';
// '/' (default) for a standalone deployment, '/haas' when sharing the domain with the community app.
const base = process.env.BASE_PATH || '/';

export default defineConfig({
  site,
  base,
  markdown: { processor: unified({ remarkPlugins: [remarkBase({ base, site })] }) },
  output: 'static', // marketing pages prerender; API routes opt out with `prerender = false`
  adapter: node({ mode: 'standalone', bodySizeLimit: 16 * 1024 }),
  trailingSlash: 'ignore',
  security: {
    // HaaS shares the community's origin, so script injected here would act as the signed-in member: hash-based
    // scripts only, like the community app (no 'unsafe-inline'). 'wasm-unsafe-eval': the Pagefind docs search.
    // Prerendered pages carry this as a <meta> tag; server.mjs adds frame-ancestors, which a <meta> CSP can't set.
    csp: {
      scriptDirective: {
        resources: ["'self'", "'wasm-unsafe-eval'"],
        // Starlight's own is:inline scripts (theme, search shortcut, sidebar state), which Astro doesn't hash. A Starlight
        // upgrade can change them: the docs e2e tests then fail with "Executing inline script violates ... CSP"; put the
        // new sha256 from that message here.
        hashes: [
          'sha256-CucRf0bf0xYD/oKdMuRRn1yhi9AJeUlkP4LSbkp47Ls=',
          'sha256-f/zAUE74ucc3JYp4r4QQvkJofoQdkOIhHYK+jeZ6eko=',
          'sha256-yiTapURQAzVYqJIJXL03Gepg/022hHZUVvS4f8isCN8=',
          'sha256-wX2yOADeV+NMngflD5uYi3vl50SHC4sfM1EmylVjlX4=',
          'sha256-7eCV4jtsr4t4knb3c4FCRPeu7GGZeOUGE3XvWix0XOQ=',
        ],
      },
      styleDirective: { resources: ["'self'", "'unsafe-inline'"] },
      directives: [
        "default-src 'self'",
        "img-src 'self' data: blob:",
        "font-src 'self'",
        "connect-src 'self'",
        "form-action 'self'",
        "base-uri 'self'",
        "object-src 'none'",
      ],
    },
  },
  integrations: [
    vue(),
    sitemap(),
    starlight({
      title: 'MeatProxy Docs',
      logo: { src: './src/assets/logo-symbol.svg', replacesTitle: false },
      favicon: '/favicon.svg',
      customCss: ['./src/styles/starlight.css'],
      sidebar: docsSidebar,
      social: [{ icon: 'github', label: 'GitHub', href: process.env.PUBLIC_GITHUB_URL || 'https://github.com/vlebo/meatproxy' }],
      disable404Route: true,
      lastUpdated: false,
      pagination: true,
    }),
  ],
  vite: { plugins: [tailwindcss()] },
});
