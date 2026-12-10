import { errorCodes } from '~/data/error-codes';
import { instances } from '~/data/instances';
import { regions } from '~/data/regions';

const errorRef = { $ref: '#/components/responses/Error' };
const humanId = {
  name: 'id',
  in: 'path',
  required: true,
  schema: { type: 'string', pattern: '^meat_[0-9a-f]{5}$' },
  example: 'meat_8f92a',
};
const ok = (description: string, example?: unknown) => ({
  description,
  content: { 'application/json': { schema: { type: 'object' }, ...(example ? { example } : {}) } },
});

export function openapi(serverUrl: string) {
  return {
    openapi: '3.1.0',
    info: {
      title: 'MeatProxy API',
      version: '0.0.1',
      summary: 'Human as a Service. Fictional.',
      description:
        'A public, stateless mock API that returns fictional data only. It does not provision resources, contact people or store anything. ' +
        'No authentication is used. CORS is open (`*`) for GET and POST. Rate limit: 60 requests per minute per client. Request bodies are limited to 16 KiB.',
      license: { name: 'MIT', identifier: 'MIT' },
    },
    servers: [{ url: `${serverUrl.replace(/\/$/, '')}/api/v1` }],
    tags: [{ name: 'Platform' }, { name: 'Catalog' }, { name: 'Humans' }, { name: 'Fun' }],
    paths: {
      '/': { get: { tags: ['Platform'], summary: 'API information', responses: { 200: ok('API metadata'), 429: errorRef } } },
      '/health': {
        get: {
          tags: ['Platform'],
          summary: 'Service health',
          responses: { 200: ok('Health', { status: 'ok', humans: 'mostly' }), 429: errorRef },
        },
      },
      '/instances': {
        get: {
          tags: ['Catalog'],
          summary: 'Instance catalog',
          parameters: [{ name: 'family', in: 'query', required: false, schema: { type: 'string' } }],
          responses: { 200: ok('List of instance types'), 400: errorRef, 429: errorRef },
        },
      },
      '/instances/{type}': {
        get: {
          tags: ['Catalog'],
          summary: 'Instance specification',
          parameters: [
            { name: 'type', in: 'path', required: true, schema: { type: 'string', enum: instances.map((i) => i.id) } },
          ],
          responses: { 200: ok('Instance type'), 404: errorRef, 429: errorRef },
        },
      },
      '/regions': { get: { tags: ['Catalog'], summary: 'Fictional regions', responses: { 200: ok('Regions'), 429: errorRef } } },
      '/pricing': {
        get: {
          tags: ['Catalog'],
          summary: 'Pricing data',
          responses: { 200: ok('Pricing models, add-ons and plans'), 429: errorRef },
        },
      },
      '/benchmarks': {
        get: { tags: ['Catalog'], summary: 'MeatBench results', responses: { 200: ok('Benchmark results'), 429: errorRef } },
      },
      '/status': {
        get: {
          tags: ['Platform'],
          summary: 'Infrastructure status (simulated)',
          responses: { 200: ok('Status'), 429: errorRef },
        },
      },
      '/humans': {
        post: {
          tags: ['Humans'],
          summary: 'Simulated provisioning',
          description:
            'Returns a generated fictional instance object. Nothing is persisted; the returned id cannot be fetched later.',
          requestBody: {
            required: true,
            content: {
              'application/json': {
                schema: { $ref: '#/components/schemas/ProvisionRequest' },
                example: { instance_type: 'h3.compute', region: 'eu-west-pub-1', caffeine_enabled: true },
              },
            },
          },
          responses: {
            201: ok('Human provisioned (fictionally)', {
              id: 'meat_8f92a',
              instance_type: 'h3.devops',
              region: 'eu-west-pub-1',
              status: 'procrastinating',
              availability: 'after_lunch',
              estimated_ready_at: 'maybe_tomorrow',
              caffeine_level: 12,
              motivation: null,
              complaints: ['This could have been an email.'],
              simulated: true,
            }),
            400: errorRef,
            403: errorRef,
            404: errorRef,
            413: errorRef,
            415: errorRef,
            429: errorRef,
          },
        },
      },
      '/humans/{id}/coffee': {
        post: {
          tags: ['Humans'],
          summary: 'Simulated refueling',
          parameters: [humanId],
          requestBody: {
            required: false,
            content: { 'application/json': { schema: { $ref: '#/components/schemas/CoffeeRequest' } } },
          },
          responses: { 200: ok('Refuel result'), 400: errorRef, 418: errorRef, 413: errorRef, 415: errorRef, 429: errorRef },
        },
      },
      '/humans/{id}/sleep': {
        post: {
          tags: ['Humans'],
          summary: 'Simulated maintenance',
          parameters: [humanId],
          requestBody: {
            required: false,
            content: { 'application/json': { schema: { $ref: '#/components/schemas/SleepRequest' } } },
          },
          responses: { 202: ok('Maintenance scheduled'), 400: errorRef, 413: errorRef, 415: errorRef, 429: errorRef },
        },
      },
      '/humans/{id}/meeting': {
        post: {
          tags: ['Humans'],
          summary: 'Simulated meeting',
          parameters: [humanId],
          requestBody: {
            required: false,
            content: { 'application/json': { schema: { $ref: '#/components/schemas/MeetingRequest' } } },
          },
          responses: { 200: ok('Meeting result'), 400: errorRef, 413: errorRef, 415: errorRef, 429: errorRef },
        },
      },
      '/errors/{code}': {
        get: {
          tags: ['Fun'],
          summary: 'Error descriptions',
          parameters: [
            { name: 'code', in: 'path', required: true, schema: { type: 'integer', enum: errorCodes.map((e) => e.code) } },
          ],
          responses: { 200: ok('Error description'), 400: errorRef, 404: errorRef, 429: errorRef },
        },
      },
      '/fortune': {
        get: {
          tags: ['Fun'],
          summary: 'Random corporate excuse',
          responses: { 200: ok('An excuse', { fortune: "It's probably DNS." }), 429: errorRef },
        },
      },
      '/openapi.json': {
        get: { tags: ['Platform'], summary: 'This document', responses: { 200: ok('OpenAPI 3.1 document'), 429: errorRef } },
      },
    },
    components: {
      schemas: {
        ProvisionRequest: {
          type: 'object',
          additionalProperties: false,
          required: ['instance_type'],
          properties: {
            instance_type: { type: 'string', enum: instances.map((i) => i.id) },
            region: { type: 'string', enum: regions.map((r) => r.id), default: 'eu-west-pub-1' },
            name: { type: 'string', minLength: 1, maxLength: 60 },
            caffeine_enabled: { type: 'boolean', default: true },
            meetings_enabled: { type: 'boolean', default: true },
            remote_work: { type: 'boolean', default: false },
            motivation_source: {
              type: 'string',
              enum: ['financial', 'fear', 'passion', 'coffee', 'mortgage', 'spite', 'undefined'],
              default: 'undefined',
            },
          },
        },
        CoffeeRequest: {
          type: 'object',
          additionalProperties: false,
          properties: {
            cups: { type: 'integer', minimum: 1, maximum: 10, default: 1 },
            type: { type: 'string', enum: ['espresso', 'filter', 'decaf', 'tea'], default: 'filter' },
          },
        },
        SleepRequest: {
          type: 'object',
          additionalProperties: false,
          properties: { hours: { type: 'number', minimum: 0.25, maximum: 16, default: 8 } },
        },
        MeetingRequest: {
          type: 'object',
          additionalProperties: false,
          properties: {
            topic: { type: 'string', maxLength: 120, default: 'Sync' },
            minutes: { type: 'integer', minimum: 5, maximum: 480, default: 60 },
          },
        },
        Error: {
          type: 'object',
          required: ['error', 'simulated'],
          properties: {
            error: {
              type: 'object',
              required: ['status', 'code', 'meaning', 'message'],
              properties: {
                status: { type: 'integer' },
                code: { type: 'string' },
                meaning: { type: 'string' },
                message: { type: 'string' },
                details: {},
              },
            },
            simulated: { type: 'boolean', const: true },
          },
        },
      },
      responses: {
        Error: { description: 'Error', content: { 'application/json': { schema: { $ref: '#/components/schemas/Error' } } } },
      },
    },
  };
}
