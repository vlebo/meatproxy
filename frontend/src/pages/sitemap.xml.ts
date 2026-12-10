import type { APIRoute } from 'astro';
import { PUBLIC_ROUTES } from '../data/routes';
import { apiSignal, INTERNAL_API } from '../lib/api';

// Static routes plus recent public threads. Profiles are omitted: indexing is opt-in per member.
export const GET: APIRoute = async ({ site }) => {
  const urls = PUBLIC_ROUTES.map(([p]) => new URL(p, site).href);
  try {
    const r = await fetch(`${INTERNAL_API}/api/v1/threads?per_page=50&sort=newest`, { signal: apiSignal() });
    if (r.ok) for (const t of (await r.json()).items) urls.push(new URL(`/meatspace/thread/${t.slug}`, site).href);
  } catch {
    /* backend down: static routes only */
  }
  const xml = `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">${urls.map((u) => `<url><loc>${u}</loc></url>`).join('')}</urlset>`;
  return new Response(xml, {
    headers: { 'Content-Type': 'application/xml; charset=utf-8', 'Cache-Control': 'public, max-age=3600' },
  });
};
