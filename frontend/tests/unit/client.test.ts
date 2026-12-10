// @vitest-environment happy-dom
import { afterEach, describe, expect, it, vi } from 'vitest';
import { call, ClientError } from '../../src/lib/client';

const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status });
const stubFetch = (...replies: Response[]) => {
  const f = vi.fn(async (_url: string, _init?: RequestInit) => replies.shift() ?? json(200, {}));
  vi.stubGlobal('fetch', f);
  return f;
};
const headersOf = (f: ReturnType<typeof stubFetch>, i: number) => new Headers(f.mock.calls[i]![1]!.headers);

afterEach(() => {
  vi.unstubAllGlobals();
  document.cookie = 'mp_csrf=; expires=Thu, 01 Jan 1970 00:00:00 GMT';
});

describe('call (browser API helper)', () => {
  it('sends no CSRF header on GET', async () => {
    const f = stubFetch(json(200, { ok: 1 }));
    expect(await call('GET', '/me')).toEqual({ ok: 1 });
    expect(f.mock.calls[0]![0]).toBe('/api/v1/me');
    expect(headersOf(f, 0).has('x-csrf-token')).toBe(false);
    expect(f.mock.calls[0]![1]!.credentials).toBe('same-origin');
  });

  it('sends the mp_csrf cookie as x-csrf-token and the body as JSON', async () => {
    document.cookie = 'mp_csrf=a%2Bb';
    const f = stubFetch(json(200, {}));
    await call('POST', '/wall', { body: 'hi' });
    expect(headersOf(f, 0).get('x-csrf-token')).toBe('a+b');
    expect(headersOf(f, 0).get('content-type')).toBe('application/json');
    expect(f.mock.calls[0]![1]!.body).toBe('{"body":"hi"}');
  });

  it('fetches a CSRF token first when there is no cookie', async () => {
    const f = stubFetch(json(200, { csrf_token: 'fresh' }), json(200, {}));
    await call('DELETE', '/wall/1');
    expect(f.mock.calls[0]![0]).toBe('/api/v1/auth/csrf');
    expect(headersOf(f, 1).get('x-csrf-token')).toBe('fresh');
  });

  it('says "busy" when the CSRF endpoint answers with an error page', async () => {
    stubFetch(new Response('<html>502</html>', { status: 502 }));
    await expect(call('POST', '/wall', {})).rejects.toEqual(new ClientError(502, 'The network is busy. Try again in a moment.'));
  });

  it('retries a stale CSRF token once, then gives up', async () => {
    document.cookie = 'mp_csrf=stale';
    const stale = () => json(403, { detail: 'CSRF check failed: token mismatch' });
    const f = stubFetch(stale(), stale(), stale());
    await expect(call('POST', '/wall', {})).rejects.toMatchObject({ status: 403 });
    expect(f).toHaveBeenCalledTimes(2);
  });

  it('turns errors into ClientError with the API detail, or a generic message', async () => {
    document.cookie = 'mp_csrf=t';
    stubFetch(json(422, { detail: 'Too many links.' }));
    await expect(call('POST', '/wall', {})).rejects.toEqual(new ClientError(422, 'Too many links.'));
    stubFetch(json(422, { detail: [{ msg: 'field required' }] }));
    await expect(call('POST', '/wall', {})).rejects.toMatchObject({ status: 422, message: expect.stringMatching(/Human error/) });
    stubFetch(new Response('not json', { status: 500 }));
    await expect(call('GET', '/wall')).rejects.toMatchObject({ status: 500 });
  });
});
