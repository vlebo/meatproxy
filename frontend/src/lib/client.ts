/** Browser-side API helper: same-origin JSON with the double-submit CSRF header. */
function cookie(name: string) {
  return document.cookie
    .split('; ')
    .find((c) => c.startsWith(`${name}=`))
    ?.slice(name.length + 1);
}

async function csrf(): Promise<string> {
  const existing = cookie('mp_csrf');
  if (existing) return decodeURIComponent(existing);
  const r = await fetch('/api/v1/auth/csrf', { credentials: 'same-origin' });
  // A 502/503 page is HTML: say what happened instead of surfacing a JSON parse error.
  if (!r.ok) throw new ClientError(r.status, 'The network is busy. Try again in a moment.');
  return (await r.json()).csrf_token;
}

export class ClientError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

export async function call<T = unknown>(method: string, path: string, body?: unknown, retried = false): Promise<T> {
  const headers: Record<string, string> = { accept: 'application/json' };
  if (method !== 'GET') headers['x-csrf-token'] = await csrf();
  if (body !== undefined) headers['content-type'] = 'application/json';
  const res = await fetch(`/api/v1${path}`, {
    method,
    headers,
    credentials: 'same-origin',
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  // A CSRF cookie left from an expired session: the server has just cleared it, so one retry fetches a fresh one.
  if (res.status === 403 && !retried && String(data.detail).startsWith('CSRF check failed'))
    return call<T>(method, path, body, true);
  if (!res.ok)
    throw new ClientError(
      res.status,
      typeof data.detail === 'string' ? data.detail : 'Something went wrong. Human error suspected.',
    );
  return data as T;
}
