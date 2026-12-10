import type { APIRoute } from 'astro';
import { SITE } from '../data/site';
export const GET: APIRoute = ({ site }) =>
  new Response(
    `# Robots are welcome.
# Humans are the point.
# (This file is a request, not access control.)

User-agent: *
Disallow: /settings
Disallow: /admin
Disallow: /signals
Disallow: /welcome
Disallow: /login
Disallow: /join
Disallow: /logout
Disallow: /forgot-password
Disallow: /reset-password
Disallow: /verify-email
Disallow: /confirm-email
Disallow: /meatspace/search
Disallow: /api/
Allow: /api/v1/feeds/
${SITE.haasUrl.startsWith('/') ? `Disallow: ${SITE.haasUrl.replace(/\/$/, '')}/api/\n` : ''}
Sitemap: ${new URL('/sitemap.xml', site)}
${SITE.haasUrl.startsWith('/') ? `Sitemap: ${new URL(`${SITE.haasUrl.replace(/\/$/, '')}/sitemap-index.xml`, site)}\n` : ''}`,
    { headers: { 'Content-Type': 'text/plain; charset=utf-8' } },
  );
