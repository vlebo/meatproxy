import type { APIRoute } from 'astro';
import { errorByCode } from '~/data/error-codes';
import { error, json, methodNotAllowed } from '~/lib/api/respond';

export const prerender = false;

export const GET: APIRoute = ({ params }) => {
  const raw = params.code ?? '';
  if (!/^\d{3}$/.test(raw)) return error(400, 'Error code must be a three-digit number.');
  const e = errorByCode(Number(raw));
  if (!e) return error(404, `No description for ${raw}. The human responsible went for coffee.`);
  return json({ data: e, simulated: true });
};

export const HEAD = GET; // uptime monitors probe with HEAD
export const ALL: APIRoute = () => methodNotAllowed('GET');
