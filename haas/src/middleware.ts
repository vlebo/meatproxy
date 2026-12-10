import { url } from '~/lib/url';
import { defineMiddleware } from 'astro:middleware';
import { CORS_HEADERS, error } from '~/lib/api/respond';
import { clientKey, createRateLimiter } from '~/lib/api/rate-limit';

const limiter = createRateLimiter(60, 60_000);
const trustProxy = process.env.TRUST_PROXY === 'true';

const FUN_HEADERS = {
  'X-Powered-By': 'Carbohydrates',
  'X-Biological-Cores': '1',
  'X-Caffeine-Status': 'Insufficient',
} as const;

export const onRequest = defineMiddleware(async (ctx, next) => {
  if (ctx.isPrerendered) return next();

  const isApi = ctx.url.pathname.startsWith(url('/api/'));
  if (isApi) {
    if (ctx.request.method === 'OPTIONS')
      return new Response(null, { status: 204, headers: { ...CORS_HEADERS, ...FUN_HEADERS } });
    const r = limiter.check(clientKey(ctx.request.headers.get('x-forwarded-for'), trustProxy, () => ctx.clientAddress));
    if (!r.allowed)
      return error(429, 'Rate limit exceeded: 60 requests per minute.', undefined, {
        ...FUN_HEADERS, // the docs promise them on every API response
        'Retry-After': String(r.retryAfter),
      });
  }

  const res = await next();
  for (const [k, v] of Object.entries(FUN_HEADERS)) res.headers.set(k, v);
  return res;
});
