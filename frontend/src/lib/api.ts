/** Server-side calls to FastAPI (forwarding the visitor's cookies) and shared types. */
import type { AstroGlobal } from 'astro';

export const INTERNAL_API = process.env.INTERNAL_API_URL || 'http://localhost:8000';
/** Every server-side call to FastAPI gives up after this; the middleware then shows the busy page instead of hanging. */
export const API_TIMEOUT_MS = 8000;
export const apiSignal = () => AbortSignal.timeout(API_TIMEOUT_MS);

export type { Me } from './types';

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

type Ctx = Pick<AstroGlobal, 'request' | 'clientAddress'> & Partial<Pick<AstroGlobal, 'locals'>>;

/** The proxy's X-Request-ID when it looks like one the backend accepts, else a fresh one. */
export const requestId = (req: Request) => {
  const rid = req.headers.get('x-request-id') ?? '';
  return /^[A-Za-z0-9-]{1,64}$/.test(rid) ? rid : crypto.randomUUID().replaceAll('-', '');
};

export async function api<T = unknown>(ctx: Ctx, path: string, init: RequestInit = {}): Promise<T> {
  return (await apiResponse(ctx, path, init)).json() as Promise<T>;
}

/** Like api() but returns the raw Response, for callers that need its headers (e.g. a refreshed session cookie). */
export async function apiResponse(ctx: Ctx, path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  const cookie = ctx.request.headers.get('cookie');
  if (cookie) headers.set('cookie', cookie);
  // Append our peer as a proxy does: the backend reads XFF right to left past private hops, so callers can't pick their IP.
  const peer = ctx.clientAddress?.replace(/^::ffff:(?=\d)/, ''); // IPv4-mapped: the backend's private ranges are IPv4
  const xff = [ctx.request.headers.get('x-forwarded-for'), peer].filter(Boolean).join(', ');
  if (xff) headers.set('x-forwarded-for', xff);
  if (ctx.locals?.requestId) headers.set('x-request-id', ctx.locals.requestId);
  const res = await fetch(`${INTERNAL_API}/api/v1${path}`, { signal: apiSignal(), ...init, headers });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      detail = (await res.json()).detail ?? detail;
    } catch {
      /* non-JSON */
    }
    throw new ApiError(res.status, typeof detail === 'string' ? detail : 'Request failed');
  }
  return res;
}

/**
 * For the page's main entity (a thread, profile, wall post…): null only when the API says 404. Anything else (backend
 * down, 503, timeout) propagates to the middleware's busy page, so an outage is never shown as "not found".
 */
export async function apiFind<T = unknown>(ctx: Ctx, path: string): Promise<T | null> {
  try {
    return await api<T>(ctx, path);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) return null;
    throw e;
  }
}

/** Like api() but returns null on any failure: only for non-critical widgets (use apiFind for a page's main entity). */
export async function apiMaybe<T = unknown>(ctx: Ctx, path: string): Promise<T | null> {
  try {
    return await api<T>(ctx, path);
  } catch (e) {
    if (e instanceof ApiError && e.status !== 404)
      console.error(`[api] ${path}: ${e.status} ${e.message} rid=${ctx.locals?.requestId}`);
    if (!(e instanceof ApiError)) console.error(`[api] ${path}: backend unreachable rid=${ctx.locals?.requestId}`);
    return null;
  }
}

export const qs = (params: Record<string, string | number | undefined | null>) => {
  const u = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== '') u.set(k, String(v));
  const s = u.toString();
  return s ? `?${s}` : '';
};

const cache = new Map<string, { at: number; value: unknown }>();
const inflight = new Map<string, Promise<unknown>>();
/** Tiny TTL cache for public, non-personalized data (site config, catalog). */
export async function cachedPublic<T>(path: string, ttlMs = 60_000): Promise<T | null> {
  const hit = cache.get(path);
  if (hit && Date.now() - hit.at < ttlMs) return hit.value as T;
  // One fetch per path at a time: a page renders many items in parallel, and each would miss a cold cache.
  let p = inflight.get(path);
  if (!p) {
    p = refresh(path, hit).finally(() => inflight.delete(path));
    inflight.set(path, p);
  }
  return p as Promise<T | null>;
}

async function refresh(path: string, hit: { value: unknown } | undefined): Promise<unknown> {
  try {
    const res = await fetch(`${INTERNAL_API}/api/v1${path}`, { signal: apiSignal() });
    if (!res.ok) return hit?.value ?? null;
    const value: unknown = await res.json();
    cache.set(path, { at: Date.now(), value });
    return value;
  } catch {
    return hit?.value ?? null;
  }
}
