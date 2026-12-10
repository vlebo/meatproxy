import type { APIRoute } from 'astro';
import { BASE } from '~/lib/url';

export const GET: APIRoute = ({ site }) => {
  const origin = (site?.href ?? 'https://meatproxy.space/').replace(/\/$/, '');
  const body = `# Robots are welcome.
# Humans are our infrastructure.

User-agent: *
Allow: /
Disallow: ${BASE}/api/

Sitemap: ${origin}${BASE}/sitemap-index.xml
`;
  return new Response(body, { headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
};
