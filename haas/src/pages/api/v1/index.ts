import { url as withBase } from '~/lib/url';
import type { APIRoute } from 'astro';
import { json, methodNotAllowed } from '~/lib/api/respond';

export const prerender = false;

export const GET: APIRoute = ({ site, url }) =>
  json({
    name: 'MeatProxy API',
    version: '0.0.1',
    description: 'Human as a Service. Fictional data only. Stateless. No authentication.',
    documentation: new URL(withBase('/docs/developer-tools/rest-api/'), site ?? url).href,
    openapi: new URL(withBase('/api/v1/openapi.json'), site ?? url).href,
    endpoints: [
      'GET /api/v1/health',
      'GET /api/v1/instances',
      'GET /api/v1/instances/{type}',
      'GET /api/v1/regions',
      'GET /api/v1/pricing',
      'GET /api/v1/benchmarks',
      'GET /api/v1/status',
      'POST /api/v1/humans',
      'POST /api/v1/humans/{id}/coffee',
      'POST /api/v1/humans/{id}/sleep',
      'POST /api/v1/humans/{id}/meeting',
      'GET /api/v1/errors/{code}',
      'GET /api/v1/fortune',
    ],
    simulated: true,
  });

export const HEAD = GET; // uptime monitors probe with HEAD
export const ALL: APIRoute = () => methodNotAllowed('GET');
