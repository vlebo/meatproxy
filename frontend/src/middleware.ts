import { defineMiddleware } from 'astro:middleware';
import { ApiError, apiResponse, requestId, type Me } from './lib/api';

const PRIVATE = /^\/(settings|signals|admin|welcome)(\/|$)/;
// The edge (Caddy) gives these prefixes a long *public* cache. A page rendered here (a 404, or /buttons/ with a slash)
// must therefore never show who is signed in: it is rendered anonymously.
const SHARED_CACHE = /^\/(_astro|fonts|buttons|brand)\//;
// HSTS only from a production build whose site is https: a dev server or a plain-http self-host must stay reachable.
const HSTS = import.meta.env.PROD && !!import.meta.env.SITE?.startsWith('https:');

export const onRequest = defineMiddleware(async (ctx, next) => {
  ctx.locals.requestId = requestId(ctx.request);
  let me: Me = { authenticated: false };
  let sessionUnknown = false; // signed in, but the backend couldn't tell us who (down, 503, timeout)
  let sessionCookies: string[] = []; // the backend slid the session's expiry: pass its fresh cookie on to the browser
  if (!ctx.isPrerendered && !SHARED_CACHE.test(ctx.url.pathname) && ctx.request.headers.get('cookie')?.includes('mp_session=')) {
    try {
      const r = await apiResponse(ctx, '/auth/me');
      sessionCookies = r.headers.getSetCookie().filter((c) => c.startsWith('mp_session='));
      me = await r.json();
    } catch (e) {
      // An invalid session is a normal 200 {authenticated:false}; a failure here means the backend is unwell.
      sessionUnknown = true;
      console.error(
        `[busy] ${ctx.url.pathname}: session check failed (${e instanceof ApiError ? e.status : 'unreachable'}) rid=${ctx.locals.requestId}`,
      );
    }
  }
  ctx.locals.me = me;
  if (PRIVATE.test(ctx.url.pathname) && !me.authenticated) {
    // Don't send a signed-in human to the login form just because the backend blinked.
    if (sessionUnknown) return secure(busyPage());
    return ctx.redirect(`/login?next=${encodeURIComponent(ctx.url.pathname + ctx.url.search)}`);
  }
  let res: Response;
  try {
    res = await next();
  } catch (e) {
    // Bad URL input the backend refused (e.g. ?page=1.5 or past the last page): "not found", not a 500.
    if (e instanceof ApiError && (e.status === 404 || e.status === 422)) return ctx.rewrite('/404');
    // The session ended while the page loaded (revoked on another device, expired): sign in again, not a 500.
    if (e instanceof ApiError && e.status === 401)
      return ctx.redirect(`/login?next=${encodeURIComponent(ctx.url.pathname + ctx.url.search)}`);
    // No longer allowed (say, a moderator demoted mid-load): the page simply isn't there for them.
    if (e instanceof ApiError && e.status === 403) return ctx.rewrite('/404');
    if (!isBusy(e)) throw e;
    console.error(
      `[busy] ${ctx.url.pathname}: ${e instanceof ApiError ? `backend ${e.status}` : 'backend unreachable or slow'} rid=${ctx.locals.requestId}`,
    );
    return secure(busyPage());
  }
  if (!ctx.isPrerendered) {
    secure(res);
    if (PRIVATE.test(ctx.url.pathname) || me.authenticated || sessionUnknown)
      res.headers.set('Cache-Control', 'private, no-store');
    // Pass on the refreshed session cookie, unless the page itself already set or cleared it.
    if (!res.headers.getSetCookie().some((c) => c.startsWith('mp_session='))) {
      for (const c of sessionCookies) res.headers.append('Set-Cookie', c);
    }
  }
  return res;
});

/** Backend overloaded or unreachable: tell the visitor to retry instead of a 404 or a generic 500. */
export function isBusy(e: unknown): boolean {
  // 429: a shared rate limit (e.g. many visitors behind one NAT) is "busy, retry", not a 500.
  if (e instanceof ApiError) return e.status === 429 || e.status === 502 || e.status === 503 || e.status === 504;
  if (e instanceof TypeError && /fetch/i.test(e.message)) return true; // connection refused, DNS, reset
  return e instanceof Error && (e.name === 'TimeoutError' || e.name === 'AbortError'); // apiSignal() fired
}

function secure(res: Response): Response {
  res.headers.set('X-Content-Type-Options', 'nosniff');
  res.headers.set('Referrer-Policy', 'strict-origin-when-cross-origin');
  if (HSTS) res.headers.set('Strict-Transport-Security', 'max-age=31536000');
  return res;
}

function busyPage(): Response {
  const html = `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>Too many humans — MeatProxy</title><link rel="icon" href="/favicon.svg" type="image/svg+xml">
<style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#eae6da;color:#20211e;font:16px/1.6 system-ui,sans-serif}
@media (prefers-color-scheme:dark){body{background:#151714;color:#eae6da}}
main{max-width:32rem;padding:2rem;border:2px solid currentColor;box-shadow:6px 6px 0 #c75d42}
h1{font:700 2rem/1.1 system-ui,sans-serif;margin:0 0 .6rem}p{margin:.4rem 0}
code{font-family:ui-monospace,monospace;font-size:.85rem;color:#c75d42}a{color:inherit}</style></head>
<body><main><p><code>503 // BIOLOGICAL NETWORK CONGESTED</code></p><h1>Too many humans.</h1>
<p>The network is a little overwhelmed right now. Nothing is broken; it just needs a moment.</p>
<p>Try again in a few seconds, or <a href="">reload</a>. Meanwhile, consider touching some grass.</p></main></body></html>`;
  return new Response(html, {
    status: 503,
    headers: {
      'Content-Type': 'text/html; charset=utf-8',
      'Retry-After': '5',
      'Cache-Control': 'no-store',
      // Hand-written outside Astro, so it gets its own CSP: no script at all.
      'Content-Security-Policy':
        "default-src 'none'; style-src 'unsafe-inline'; img-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
    },
  });
}
