import type { APIRoute } from 'astro';
import { families, instances } from '~/data/instances';
import { error, json, methodNotAllowed } from '~/lib/api/respond';

export const prerender = false;

export const GET: APIRoute = ({ url }) => {
  const family = url.searchParams.get('family');
  if (family && !families.some((f) => f.id === family))
    return error(400, `Unknown family "${family.slice(0, 40)}".`, { allowed: families.map((f) => f.id) });
  const data = family ? instances.filter((i) => i.family === family) : instances;
  return json({ data, count: data.length, simulated: true });
};

export const HEAD = GET; // uptime monitors probe with HEAD
export const ALL: APIRoute = () => methodNotAllowed('GET');
