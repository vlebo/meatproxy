import type { APIRoute } from 'astro';
import { apiSignal, INTERNAL_API } from '../../lib/api';

const DIRECTIONS = new Set(['next', 'previous', 'random']);

// /webring/next|previous|random. Resolved server-side against approved sites only: never redirects to a
// caller-supplied URL.
export const GET: APIRoute = async ({ params, url, redirect, rewrite }) => {
  const direction = params.direction ?? '';
  if (!DIRECTIONS.has(direction)) return rewrite('/404');
  const site = url.searchParams.get('site') ?? '';
  try {
    const res = await fetch(`${INTERNAL_API}/api/v1/webring/go?direction=${direction}&site=${encodeURIComponent(site)}`, {
      redirect: 'manual',
      signal: apiSignal(),
    });
    const loc = res.headers.get('location');
    if (loc) return redirect(loc, 302);
  } catch {
    /* fall through */
  }
  return redirect('/webring', 302);
};
