import { describe, expect, it } from 'vitest';
import { checkProvision, fictionalHuman, HUMAN_ID, provisionSchema, actionSchemas } from '~/lib/api/humans';
import { error, readJson, MAX_BODY_BYTES } from '~/lib/api/respond';
import { bucket, clientKey, createRateLimiter } from '~/lib/api/rate-limit';
import { openapi } from '~/lib/api/openapi';

const req = (body: string, type = 'application/json') =>
  new Request('http://x/api/v1/humans', { method: 'POST', headers: { 'content-type': type }, body });

describe('API validation', () => {
  it('applies defaults and accepts a minimal body', () => {
    const r = provisionSchema.parse({ instance_type: 'h3.devops' });
    expect(r).toMatchObject({ region: 'eu-west-pub-1', caffeine_enabled: true, motivation_source: 'undefined' });
  });

  it('rejects unknown keys and wrong types', () => {
    expect(provisionSchema.safeParse({ instance_type: 'h3.devops', admin: true }).success).toBe(false);
    expect(provisionSchema.safeParse({ instance_type: 3 }).success).toBe(false);
    expect(provisionSchema.safeParse({ instance_type: 'h3.devops', motivation_source: 'love' }).success).toBe(false);
  });

  it('maps unknown types/regions to 404 and the moon to 403', () => {
    expect(checkProvision(provisionSchema.parse({ instance_type: 'h9.robot' }))).toMatchObject({ ok: false, status: 404 });
    expect(checkProvision(provisionSchema.parse({ instance_type: 'h3.devops', region: 'mars-1' }))).toMatchObject({
      ok: false,
      status: 404,
    });
    expect(checkProvision(provisionSchema.parse({ instance_type: 'h3.devops', region: 'moon-1' }))).toMatchObject({
      ok: false,
      status: 403,
    });
  });

  it('generates a well-formed fictional human', () => {
    const h = fictionalHuman(provisionSchema.parse({ instance_type: 'h3.devops' }), 1);
    expect(h.id).toMatch(HUMAN_ID);
    expect(h.simulated).toBe(true);
    expect(fictionalHuman(provisionSchema.parse({ instance_type: 'h3.devops' }), 1)).toEqual(h);
  });

  it('bounds action parameters', () => {
    expect(actionSchemas.coffee.safeParse({ cups: 50 }).success).toBe(false);
    expect(actionSchemas.sleep.safeParse({ hours: 0 }).success).toBe(false);
    expect(actionSchemas.meeting.parse({})).toEqual({ topic: 'Sync', minutes: 60 });
  });

  it('readJson enforces content type, JSON syntax and size', async () => {
    const statusOf = async (r: Request) => {
      const out = await readJson(r, provisionSchema);
      return 'response' in out ? out.response.status : 200;
    };
    expect(await statusOf(req('{"instance_type":"h3.devops"}'))).toBe(200);
    expect(await statusOf(req('{"instance_type":"h3.devops"}', 'text/plain'))).toBe(415);
    expect(await statusOf(req('{nope'))).toBe(400);
    expect(await statusOf(req(JSON.stringify({ instance_type: 'x'.repeat(MAX_BODY_BYTES) })))).toBe(413);
  });
});

describe('rate limiter', () => {
  it('allows up to the limit per window, then recovers', () => {
    const l = createRateLimiter(3, 1000);
    expect([1, 2, 3, 4].map(() => l.check('a', 0).allowed)).toEqual([true, true, true, false]);
    expect(l.check('b', 0).allowed).toBe(true);
    expect(l.check('a', 1001).allowed).toBe(true);
  });

  it('evicts expired windows before a client that is blocked right now', () => {
    const l = createRateLimiter(1, 1000, 3);
    l.check('u', 0);
    l.check('old', 1); // expires at 1001
    l.check('u', 1000); // new window for u: u moves to the back of the map
    expect(l.check('u', 1000).allowed).toBe(false);
    l.check('old2', 1000); // map full
    l.check('new', 1002); // must evict the expired 'old', not the blocked 'u'
    expect(l.check('u', 1003).allowed).toBe(false);
  });

  it('when every window is fresh, evicts the oldest window, not the earliest-seen client', () => {
    const l = createRateLimiter(1, 1000, 3);
    l.check('u', 0);
    l.check('a', 500);
    l.check('u', 1000); // u renewed and blocked
    l.check('b', 1001); // map full
    l.check('c', 1002); // evicts 'a' (window from 500), not 'u' (window from 1000)
    expect(l.check('u', 1003).allowed).toBe(false);
  });

  it('keys on the rightmost X-Forwarded-For hop behind a trusted proxy', () => {
    const socket = () => '10.0.0.5';
    expect(clientKey('spoofed, 1.2.3.4', true, socket)).toBe('1.2.3.4');
    expect(clientKey('1.2.3.4', true, socket)).toBe('1.2.3.4');
    expect(clientKey('1.2.3.4, ', true, socket)).toBe('10.0.0.5'); // empty last hop: fall back to the socket
  });

  it('ignores X-Forwarded-For unless the proxy is trusted', () => {
    expect(clientKey('1.2.3.4', false, () => '10.0.0.5')).toBe('10.0.0.5');
    expect(clientKey(null, true, () => '10.0.0.5')).toBe('10.0.0.5');
    expect(
      clientKey(null, false, () => {
        throw new Error('no address');
      }),
    ).toBe('unknown');
  });
});

describe('openapi', () => {
  it('is a 3.1 document covering every endpoint', () => {
    const doc = openapi('https://example.test');
    expect(doc.openapi).toBe('3.1.0');
    expect(Object.keys(doc.paths)).toEqual(
      expect.arrayContaining(['/humans', '/humans/{id}/coffee', '/errors/{code}', '/fortune', '/status']),
    );
    expect(doc.servers[0]!.url).toBe('https://example.test/api/v1');
  });
});

describe('rate-limit buckets', () => {
  it('groups IPv6 by /64 and keeps IPv4 as is', () => {
    expect(bucket('1.2.3.4')).toBe('1.2.3.4');
    expect(bucket('::ffff:1.2.3.4')).toBe('1.2.3.4');
    expect(bucket('2001:db8:1:2:aaaa::1')).toBe('2001:db8:1:2::/64');
    expect(bucket('2001:db8:1:2:bbbb:cccc:dddd:eeee')).toBe('2001:db8:1:2::/64');
    expect(bucket('2001:0DB8:0001:0002::5%eth0')).toBe('2001:db8:1:2::/64');
    expect(bucket('2001:db8::1')).toBe('2001:db8:0:0::/64');
    expect(clientKey('2001:db8:1:2::9', true, () => 'x')).toBe('2001:db8:1:2::/64');
  });
});

describe('CORS', () => {
  it('lets browsers on other origins read Retry-After on a 429', () => {
    const r = error(429, 'slow down', undefined, { 'Retry-After': '30' });
    expect(r.headers.get('Access-Control-Expose-Headers')).toContain('Retry-After');
    expect(r.headers.get('Retry-After')).toBe('30');
  });
});
