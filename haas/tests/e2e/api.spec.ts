import { expect, test } from '@playwright/test';

test.describe('mock API', () => {
  test('GET endpoints return JSON with fun headers', async ({ request }) => {
    for (const path of [
      '/api/v1',
      '/api/v1/health',
      '/api/v1/instances',
      '/api/v1/instances/h3.devops',
      '/api/v1/regions',
      '/api/v1/pricing',
      '/api/v1/benchmarks',
      '/api/v1/status',
      '/api/v1/errors/418',
      '/api/v1/fortune',
      '/api/v1/openapi.json',
    ]) {
      const res = await request.get('.' + path);
      expect(res.status(), path).toBe(200);
      expect(res.headers()['content-type']).toContain('application/json');
      expect(res.headers()['x-powered-by']).toBe('Carbohydrates');
      expect(res.headers()['access-control-allow-origin']).toBe('*');
    }
  });

  test('OpenAPI server URL uses SITE_URL and the base path, not the bind address', async ({ request }) => {
    const base = (process.env.BASE_PATH ?? '/').replace(/\/$/, '');
    const doc = await (await request.get('./api/v1/openapi.json')).json();
    expect(doc.servers[0].url).toBe(`https://meatproxy.space${base}/api/v1`);
  });

  test('instances filter by family', async ({ request }) => {
    const body = await (await request.get('./api/v1/instances?family=management')).json();
    expect(body.count).toBe(3);
    expect((await request.get('./api/v1/instances?family=robots')).status()).toBe(400);
  });

  test('provisioning returns a fictional human', async ({ request }) => {
    const res = await request.post('./api/v1/humans', {
      data: { instance_type: 'h3.devops', region: 'eu-west-pub-1', caffeine_enabled: true },
    });
    expect(res.status()).toBe(201);
    const h = await res.json();
    expect(h).toMatchObject({ instance_type: 'h3.devops', region: 'eu-west-pub-1', simulated: true });
    expect(h.id).toMatch(/^meat_[0-9a-f]{5}$/);
  });

  test('actions return simulated results', async ({ request }) => {
    expect((await request.post('./api/v1/humans/meat_8f92a/coffee', { data: { cups: 2 } })).status()).toBe(200);
    expect((await request.post('./api/v1/humans/meat_8f92a/sleep', { data: {} })).status()).toBe(202);
    expect((await request.post('./api/v1/humans/meat_8f92a/meeting', { data: { minutes: 30 } })).status()).toBe(200);
    expect((await request.post('./api/v1/humans/meat_8f92a/coffee', { data: { type: 'tea' } })).status()).toBe(418);
    // Inherited object names are not actions: a 404, not a crash.
    for (const name of ['toString', 'constructor', '__proto__'])
      expect((await request.post(`./api/v1/humans/meat_8f92a/${name}`)).status()).toBe(404);
  });

  test('an action body without a content type is refused, not silently ignored', async ({ baseURL }) => {
    // A typeless Blob makes fetch send no Content-Type header at all.
    const res = await fetch(new URL('./api/v1/humans/meat_8f92a/coffee', `${baseURL}/`.replace(/\/+$/, '/')), {
      method: 'POST',
      body: new Blob(['{"type":"tea"}']),
    });
    expect(res.status).toBe(415);
  });

  test('invalid input returns safe, structured errors', async ({ request }) => {
    const cases: [Promise<import('@playwright/test').APIResponse>, number][] = [
      [request.post('./api/v1/humans', { data: { instance_type: 7 } }), 400],
      [request.post('./api/v1/humans', { data: { instance_type: 'h3.devops', sudo: true } }), 400],
      [request.post('./api/v1/humans', { data: { instance_type: 'h9.robot' } }), 404],
      [request.post('./api/v1/humans', { data: { instance_type: 'h3.devops', region: 'moon-1' } }), 403],
      [request.post('./api/v1/humans', { data: 'not json', headers: { 'content-type': 'application/json' } }), 400],
      [request.post('./api/v1/humans', { data: 'hello', headers: { 'content-type': 'text/plain' } }), 415],
      [request.post('./api/v1/humans', { data: { instance_type: 'x'.repeat(20_000) } }), 413],
      [request.post('./api/v1/humans/not-an-id/coffee', { data: {} }), 400],
      [request.post('./api/v1/humans/meat_8f92a/fire', { data: {} }), 404],
      [request.delete('./api/v1/health'), 405],
      [request.get('./api/v1/nope'), 404],
      [request.get('./api/v1/errors/abc'), 400],
    ];
    for (const [p, status] of cases) {
      const res = await p;
      expect(res.status()).toBe(status);
      const body = await res.json();
      expect(body.simulated).toBe(true);
      expect(body.error.status).toBe(status);
      expect(typeof body.error.meaning).toBe('string');
      expect(JSON.stringify(body)).not.toMatch(/\n\s+at |node_modules|\/home\//); // no stack traces or paths
    }
  });

  test('CORS preflight', async ({ request }) => {
    const res = await request.fetch('./api/v1/humans', { method: 'OPTIONS' });
    expect(res.status()).toBe(204);
    expect(res.headers()['access-control-allow-methods']).toContain('POST');
  });

  test('RSS, robots, humans and sitemap are served', async ({ request }) => {
    const rss = await request.get('./status/rss.xml');
    expect(rss.headers()['content-type']).toContain('xml');
    expect(await rss.text()).toContain('<rss version="2.0">');
    expect(await (await request.get('./robots.txt')).text()).toContain('Humans are our infrastructure.');
    expect((await request.get('./humans.txt')).status()).toBe(200);
    expect((await request.get('./sitemap-index.xml')).status()).toBe(200);
  });
});
