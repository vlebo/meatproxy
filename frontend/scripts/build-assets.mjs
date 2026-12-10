// Renders raster assets (OG image, 88x31 PNG buttons) from the SVG sources using Playwright's Chromium.
// Run after `astro build` against a running server:  node scripts/build-assets.mjs http://localhost:4321
import { chromium } from '@playwright/test'; // re-exports playwright's chromium: no undeclared dependency
import { writeFile, mkdir, readFile } from 'node:fs/promises';

const base = process.argv[2] || 'http://localhost:4321';
const b = await chromium.launch();
const p = await b.newPage({ viewport: { width: 1200, height: 630 } });

// The site's own fonts, so the card matches it (system fallbacks otherwise).
const font = async (family, weight, file) =>
  `@font-face{font-family:'${family}';font-weight:${weight};src:url(data:font/woff2;base64,${(await readFile(`public/fonts/${file}`)).toString('base64')})}`;
const fonts =
  (await font('Space Grotesk', 700, 'space-grotesk-latin-700-normal.woff2')) +
  (await font('IBM Plex Mono', 600, 'ibm-plex-mono-latin-600-normal.woff2'));

await p.setContent(
  `<html><head><style>${fonts}</style></head><body style="margin:0;width:1200px;height:630px;background:#eae6da;font-family:'Space Grotesk',sans-serif">
<div style="position:absolute;inset:24px;border:6px solid #20211e;background:#eae6da">
  <div style="background:#20211e;color:#f0907a;font:600 26px 'IBM Plex Mono',monospace;padding:16px 28px;letter-spacing:4px">MEATPROXY.SPACE // THE BIOLOGICAL INTERNET</div>
  <div style="position:absolute;right:56px;top:140px;width:300px;height:300px">${(await readFile('public/brand/symbol.svg', 'utf8')).replace('<svg ', '<svg width="300" height="300" ')}</div>
  <div style="padding:48px 28px 0;font-weight:700;font-size:96px;line-height:1;color:#20211e">The Internet.<br>For humans.<br><span style="background:#f0907a">By humans.</span></div>
  <div style="position:absolute;bottom:28px;left:28px;font:600 24px 'IBM Plex Mono',monospace;color:#55554b">NO ALGORITHMS · NO GPU REQUIRED · JUST MEAT BEING MEAT</div>
</div></body></html>`,
  { waitUntil: 'networkidle' },
);
await mkdir('public/brand', { recursive: true });
await writeFile('public/brand/og.png', await p.screenshot({ type: 'png' }));

const slugs = await (
  await fetch(`${base}/buttons`)
)
  .text()
  .then((h) => [...new Set([...h.matchAll(/\/buttons\/([a-z0-9-]+)\.svg/g)].map((m) => m[1]))]);
await mkdir('public/buttons', { recursive: true });
await p.setViewportSize({ width: 88, height: 31 });
for (const s of slugs) {
  await p.goto(`${base}/buttons/${s}.svg`);
  await writeFile(`public/buttons/${s}.png`, await p.screenshot({ type: 'png', clip: { x: 0, y: 0, width: 88, height: 31 } }));
}
console.log(`og.png + ${slugs.length} button PNGs written`);
await b.close();
