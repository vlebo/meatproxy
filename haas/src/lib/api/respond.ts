import { z } from 'astro/zod';
import { errorByCode } from '~/data/error-codes';

export const CORS_HEADERS = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
  'Access-Control-Allow-Headers': 'Content-Type',
  'Access-Control-Max-Age': '86400',
  'Access-Control-Expose-Headers': 'Retry-After', // other origins can't read it otherwise, and the docs' retry helper does
} as const;

const BASE_HEADERS = {
  'Content-Type': 'application/json; charset=utf-8',
  'Cache-Control': 'no-store',
  ...CORS_HEADERS,
};

export function json(data: unknown, status = 200, headers: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(data, null, 2), { status, headers: { ...BASE_HEADERS, ...headers } });
}

/** Consistent error body. Real HTTP semantics, with the humorous meaning as a supplement. */
export function error(status: number, message: string, details?: unknown, headers: Record<string, string> = {}): Response {
  const e = errorByCode(status);
  return json(
    {
      error: {
        status,
        code: e?.http ?? 'Error',
        meaning: e?.meaning ?? 'Human is confused',
        message,
        ...(details ? { details } : {}),
      },
      simulated: true,
    },
    status,
    headers,
  );
}

export const MAX_BODY_BYTES = 16 * 1024;

/** Reads and validates a JSON body. Returns either parsed data or a ready-to-send error Response. */
export async function readJson<T extends z.ZodType>(
  request: Request,
  schema: T,
): Promise<{ data: z.infer<T> } | { response: Response }> {
  const type = request.headers.get('content-type') ?? '';
  if (!type.toLowerCase().startsWith('application/json'))
    return { response: error(415, 'Content-Type must be application/json.') };
  const declared = Number(request.headers.get('content-length') ?? '0');
  if (declared > MAX_BODY_BYTES) return { response: error(413, `Request body exceeds ${MAX_BODY_BYTES} bytes.`) };
  let text: string;
  try {
    text = await request.text();
  } catch {
    return { response: error(413, `Request body exceeds ${MAX_BODY_BYTES} bytes.`) };
  }
  if (text.length > MAX_BODY_BYTES) return { response: error(413, `Request body exceeds ${MAX_BODY_BYTES} bytes.`) };
  let raw: unknown;
  try {
    raw = text ? JSON.parse(text) : {};
  } catch {
    return { response: error(400, 'Request body is not valid JSON.') };
  }
  const r = schema.safeParse(raw);
  if (!r.success) {
    return {
      response: error(
        400,
        'Request body failed validation.',
        r.error.issues.slice(0, 10).map((i) => ({ path: i.path.join('.'), message: i.message })),
      ),
    };
  }
  return { data: r.data };
}

export const methodNotAllowed = (allowed: string) =>
  error(405, `Method not allowed. Use ${allowed}.`, undefined, {
    Allow: `${allowed === 'GET' ? 'GET, HEAD' : allowed}, OPTIONS`, // every GET endpoint also answers HEAD
  });
