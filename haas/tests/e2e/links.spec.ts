import { expect, test } from '@playwright/test';

// Crawls every internal page reachable from the homepage (docs included) and checks every internal link.
test('no broken internal links', async ({ request, baseURL }) => {
  test.setTimeout(180_000);
  const origin = new URL(baseURL!).origin;
  const base = new URL(baseURL!).pathname.replace(/\/$/, '');
  const queue = [base + '/'];
  const seen = new Set(queue);
  const broken: string[] = [];

  while (queue.length) {
    const path = queue.shift()!;
    const res = await request.get(path);
    if (res.status() >= 400) {
      broken.push(`${path} -> ${res.status()}`);
      continue;
    }
    if (!res.headers()['content-type']?.includes('text/html')) continue;
    const html = await res.text();
    for (const m of html.matchAll(/href="([^"#]+)/g)) {
      const url = new URL(m[1]!.replace(/&amp;/g, '&'), origin + path);
      if (url.origin !== origin) continue;
      if (url.pathname !== base && !url.pathname.startsWith(base + '/')) {
        // Under a base path every own link must carry it; only '← Meatspace' (/) leaves for the community app.
        if (url.pathname !== '/') broken.push(`${path} -> ${url.pathname} (outside ${base}/)`);
        continue;
      }
      const p = url.pathname + url.search;
      if (
        seen.has(p) ||
        /\.(css|js|svg|png|xml|txt|json|woff2?)$/.test(url.pathname) ||
        p.startsWith('/_astro/') ||
        p.startsWith('/pagefind/')
      )
        continue;
      seen.add(p);
      queue.push(p);
    }
  }
  expect(broken).toEqual([]);
  expect(seen.size).toBeGreaterThan(40);
});
