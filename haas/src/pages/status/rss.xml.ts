import { BASE } from '~/lib/url';
import type { APIRoute } from 'astro';
import { incidents } from '~/data/incidents';

const esc = (s: string) =>
  s.replace(/[<>&'"]/g, (c) => ({ '<': '&lt;', '>': '&gt;', '&': '&amp;', "'": '&apos;', '"': '&quot;' })[c]!);

export const GET: APIRoute = ({ site }) => {
  const base = (site?.href ?? 'https://meatproxy.space/').replace(/\/$/, '') + BASE;
  const items = incidents
    .map((inc) => {
      const last = inc.updates.at(-1)!;
      const body = inc.updates.map((u) => `${u.at} [${u.status}] ${u.message}`).join('\n');
      return `    <item>
      <title>${esc(inc.title)}</title>
      <link>${base}/status#${inc.id}</link>
      <guid isPermaLink="false">${inc.id}</guid>
      <pubDate>${new Date(inc.updates[0]!.at).toUTCString()}</pubDate>
      <category>${esc(last.status)}</category>
      <description>${esc(body)}</description>
    </item>`;
    })
    .join('\n');
  const xml = `<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>MeatProxy Status (simulated)</title>
    <link>${base}/status</link>
    <description>Fictional incidents from MeatProxy, a satirical Human as a Service provider.</description>
    <language>en</language>
${items}
  </channel>
</rss>
`;
  return new Response(xml, { headers: { 'Content-Type': 'application/rss+xml; charset=utf-8' } });
};
