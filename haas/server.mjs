// Production entry: the Astro node server, plus headers every response needs. Prerendered pages are files the adapter
// serves before Astro middleware runs, and their <meta> CSP cannot forbid framing (HaaS shares the community's origin).
import http from 'node:http';

process.env.ASTRO_NODE_AUTOSTART = 'disabled';
const { handler } = await import('./dist/server/entry.mjs');

const host = process.env.HOST ?? 'localhost';
const port = Number(process.env.PORT ?? 4321);

http
  .createServer((req, res) => {
    res.setHeader('Content-Security-Policy', "frame-ancestors 'none'"); // enforced alongside each page's <meta> CSP
    res.setHeader('X-Frame-Options', 'DENY'); // the same, for browsers without frame-ancestors
    res.setHeader('X-Content-Type-Options', 'nosniff');
    handler(req, res);
  })
  .listen(port, host, () => console.log(`HaaS listening on http://${host}:${port}`));
