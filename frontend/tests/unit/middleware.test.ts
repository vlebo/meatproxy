import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('astro:middleware', () => ({ defineMiddleware: (fn: unknown) => fn }));
const { onRequest, isBusy } = await import('../../src/middleware');
const { ApiError } = await import('../../src/lib/api');

type Handler = (ctx: unknown, next: () => Promise<Response>) => Promise<Response>;
const run = onRequest as unknown as Handler;

function context(path: string, cookie?: string) {
  const url = new URL(`http://site.test${path}`);
  return {
    isPrerendered: false,
    url,
    locals: {} as Record<string, unknown>,
    request: new Request(url, { headers: cookie ? { cookie } : {} }),
    redirect: (to: string) => new Response(null, { status: 302, headers: { location: to } }),
    rewrite: (to: string) => new Response(to, { status: 404 }),
  };
}
const ok = async () => new Response('page', { status: 200 });
const backendDown = () =>
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => {
      throw new TypeError('fetch failed');
    }),
  );

afterEach(() => vi.unstubAllGlobals());

describe('middleware during backend trouble', () => {
  it('shows the busy page to a signed-in human on a private page instead of the login form', async () => {
    backendDown();
    const res = await run(context('/settings/profile', 'mp_session=abc'), ok);
    expect(res.status).toBe(503);
    expect(res.headers.get('retry-after')).toBe('5');
    // Hand-written outside Astro: it must still carry a script-free CSP and the usual headers.
    expect(res.headers.get('content-security-policy')).toContain("default-src 'none'");
    expect(res.headers.get('x-content-type-options')).toBe('nosniff');
    expect(res.headers.get('referrer-policy')).toBe('strict-origin-when-cross-origin');
  });

  it('renders public pages anonymously, never cached', async () => {
    backendDown();
    const ctx = context('/', 'mp_session=abc');
    const res = await run(ctx, ok);
    expect(res.status).toBe(200);
    expect(ctx.locals.me).toEqual({ authenticated: false });
    expect(res.headers.get('cache-control')).toBe('private, no-store');
  });

  it('still sends anonymous visitors to login, keeping the query string', async () => {
    const res = await run(context('/settings/profile?tab=links'), ok);
    expect(res.status).toBe(302);
    expect(res.headers.get('location')).toBe('/login?next=%2Fsettings%2Fprofile%3Ftab%3Dlinks');
  });

  it('maps page-level failures: outages to 503, bad input to 404, real bugs stay errors', async () => {
    const fail = (e: unknown) => async () => {
      throw e;
    };
    expect((await run(context('/wall/12'), fail(new ApiError(503, 'busy')))).status).toBe(503);
    expect((await run(context('/wall/12'), fail(new DOMException('slow', 'TimeoutError')))).status).toBe(503);
    expect((await run(context('/wall/12'), fail(new ApiError(404, 'gone')))).status).toBe(404);
    await expect(run(context('/wall/12'), fail(new ApiError(500, 'bug')))).rejects.toMatchObject({ status: 500 });
    // The session ended mid-load: back to login, keeping the place; no longer allowed: not found.
    const signedOut = await run(context('/signals?page=2'), fail(new ApiError(401, 'gone')));
    expect([signedOut.status, signedOut.headers.get('location')]).toEqual([302, '/login?next=%2Fsignals%3Fpage%3D2']);
    expect((await run(context('/wall/12'), fail(new ApiError(403, 'no')))).status).toBe(404);
  });

  it('recognises busy errors', () => {
    expect(isBusy(new ApiError(502, ''))).toBe(true);
    expect(isBusy(new TypeError('fetch failed'))).toBe(true);
    expect(isBusy(new DOMException('x', 'AbortError'))).toBe(true);
    expect(isBusy(new ApiError(500, ''))).toBe(false);
    expect(isBusy(new Error('boom'))).toBe(false);
  });
});

describe('paths the edge caches publicly', () => {
  it('never look up the session, so a 404 there cannot carry a username', async () => {
    const fetchSpy = vi.fn(async () => new Response(JSON.stringify({ authenticated: true, username: 'alice' })));
    vi.stubGlobal('fetch', fetchSpy);
    for (const path of ['/buttons/', '/fonts/nope.woff2', '/brand/x', '/_astro/nope.js']) {
      const ctx = context(path, 'mp_session=abc');
      await run(ctx, ok);
      expect(ctx.locals.me).toEqual({ authenticated: false });
    }
    expect(fetchSpy).not.toHaveBeenCalled();
  });
});

describe('sliding session', () => {
  const me = (setCookie?: string) =>
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => {
        const headers = new Headers({ 'content-type': 'application/json' });
        if (setCookie) headers.append('set-cookie', setCookie);
        headers.append('set-cookie', 'other=1; Path=/');
        return new Response(JSON.stringify({ authenticated: true, username: 'alice' }), { headers });
      }),
    );

  it('passes the refreshed session cookie from /auth/me on to the browser', async () => {
    me('mp_session=abc; Max-Age=2592000; HttpOnly; Path=/; SameSite=lax');
    const res = await run(context('/', 'mp_session=abc'), ok);
    expect(res.headers.getSetCookie()).toEqual(['mp_session=abc; Max-Age=2592000; HttpOnly; Path=/; SameSite=lax']);
  });

  it('adds nothing when the backend did not refresh, or the page set the cookie itself', async () => {
    me();
    expect((await run(context('/', 'mp_session=abc'), ok)).headers.getSetCookie()).toEqual([]);
    me('mp_session=abc; Max-Age=2592000');
    const page = async () => new Response('page', { headers: { 'set-cookie': 'mp_session=; Max-Age=0' } });
    expect((await run(context('/', 'mp_session=abc'), page)).headers.getSetCookie()).toEqual(['mp_session=; Max-Age=0']);
  });
});

describe('request id', () => {
  it('reuses a valid proxy id, else makes one, and sends it to the backend and the error log', async () => {
    const fetchSpy = vi.fn(async (_url: string, _init?: RequestInit) => {
      throw new TypeError('fetch failed');
    });
    vi.stubGlobal('fetch', fetchSpy);
    const log = vi.spyOn(console, 'error').mockImplementation(() => {});
    const ctx = context('/', 'mp_session=abc');
    ctx.request.headers.set('x-request-id', 'edge-123');
    await run(ctx, ok);
    expect(new Headers(fetchSpy.mock.calls[0]![1]!.headers).get('x-request-id')).toBe('edge-123');
    expect(log.mock.calls[0]![0]).toContain('rid=edge-123');

    const bad = context('/');
    bad.request.headers.set('x-request-id', 'has spaces; and=more');
    await run(bad, ok);
    expect(bad.locals.requestId).toMatch(/^[a-f0-9]{32}$/);
    log.mockRestore();
  });
});
