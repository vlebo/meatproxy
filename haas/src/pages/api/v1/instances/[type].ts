import type { APIRoute } from 'astro';
import { instanceById } from '~/data/instances';
import { error, json, methodNotAllowed } from '~/lib/api/respond';

export const prerender = false;

export const GET: APIRoute = ({ params }) => {
  const inst = instanceById(params.type ?? '');
  if (!inst) return error(404, `Instance type "${(params.type ?? '').slice(0, 40)}" not found.`);
  return json({ data: inst, simulated: true });
};

export const HEAD = GET; // uptime monitors probe with HEAD
export const ALL: APIRoute = () => methodNotAllowed('GET');
