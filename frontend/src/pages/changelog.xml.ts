import { escapeHtml as esc } from '../lib/format';
import type { APIRoute } from 'astro';
import { RELEASES } from '../data/changelog';
export const prerender = true;

export const GET: APIRoute = ({ site }) => {
  const base = site!.href.replace(/\/$/, '');
  const items = RELEASES.map(
    (r) =>
      `<item><title>MeatProxy ${esc(r.v)}</title><link>${base}/changelog</link><guid isPermaLink="false">meatproxy-${esc(r.v)}</guid><description>${esc(r.notes.join(' '))}</description><pubDate>${new Date(`${r.date}T00:00:00Z`).toUTCString()}</pubDate></item>`,
  ).join('');
  const xml = `<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>MeatProxy // Changelog</title><link>${base}/changelog</link><description>Actual releases of this website.</description>${items}</channel></rss>`;
  return new Response(xml, { headers: { 'Content-Type': 'application/rss+xml; charset=utf-8' } });
};
