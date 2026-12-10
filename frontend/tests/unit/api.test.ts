import { afterEach, describe, expect, it, vi } from 'vitest';
import { api, ApiError, apiFind } from '../../src/lib/api';
import config from '../../astro.config.mjs';

const ctx = { request: new Request('http://site.test/x', { headers: { cookie: 'mp_session=abc' } }) } as never;
const reply =
  (status: number, body: unknown = {}) =>
  async (_url?: string, _init?: RequestInit) =>
    new Response(JSON.stringify(body), { status });

afterEach(() => vi.unstubAllGlobals());

describe("apiFind (a page's main entity)", () => {
  it('returns null only for a genuine 404', async () => {
    vi.stubGlobal('fetch', vi.fn(reply(404, { detail: 'Not found.' })));
    expect(await apiFind(ctx, '/threads/x')).toBeNull();
  });

  it('propagates outages so the middleware shows the busy page, not "not found"', async () => {
    vi.stubGlobal('fetch', vi.fn(reply(503, { detail: 'busy' })));
    await expect(apiFind(ctx, '/threads/x')).rejects.toMatchObject({ status: 503 });
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => {
        throw new TypeError('fetch failed');
      }),
    );
    await expect(apiFind(ctx, '/threads/x')).rejects.toBeInstanceOf(TypeError);
  });
});

describe('api', () => {
  it('forwards the cookie and always sets a timeout signal', async () => {
    const fetch = vi.fn(reply(200, { ok: true }));
    vi.stubGlobal('fetch', fetch);
    await api(ctx, '/auth/me');
    const init = fetch.mock.calls[0]![1]!;
    expect(new Headers(init.headers).get('cookie')).toBe('mp_session=abc');
    expect(init.signal).toBeInstanceOf(AbortSignal);
  });

  it.each([
    // Behind Caddy (private peer): the backend skips the trusted hop and counts the visitor.
    ['203.0.113.7', '172.18.0.5', '203.0.113.7, 172.18.0.5'],
    // Reached directly with a forged header: the real peer stays rightmost, so the backend counts it.
    ['1.2.3.4', '198.51.100.9', '1.2.3.4, 198.51.100.9'],
    [null, '::ffff:198.51.100.9', '198.51.100.9'],
  ])('forwards X-Forwarded-For %s from peer %s as "%s"', async (incoming, peer, sent) => {
    const fetch = vi.fn(reply(200, {}));
    vi.stubGlobal('fetch', fetch);
    const request = new Request('http://site.test/x', { headers: incoming ? { 'x-forwarded-for': incoming } : {} });
    await api({ request, clientAddress: peer }, '/search?q=dns');
    expect(new Headers(fetch.mock.calls[0]![1]!.headers).get('x-forwarded-for')).toBe(sent);
  });

  it('never trusts X-Forwarded-For for clientAddress (allowedDomains unset)', () => {
    expect(config.security?.allowedDomains).toBeUndefined();
  });

  it('turns API errors into ApiError with the detail message', async () => {
    vi.stubGlobal('fetch', vi.fn(reply(422, { detail: 'Too many links.' })));
    await expect(api(ctx, '/wall')).rejects.toEqual(new ApiError(422, 'Too many links.'));
  });
});
