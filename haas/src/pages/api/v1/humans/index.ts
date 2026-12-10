import type { APIRoute } from 'astro';
import { checkProvision, fictionalHuman, provisionSchema } from '~/lib/api/humans';
import { error, json, methodNotAllowed, readJson } from '~/lib/api/respond';

export const prerender = false;

export const POST: APIRoute = async ({ request }) => {
  const body = await readJson(request, provisionSchema);
  if ('response' in body) return body.response;
  const check = checkProvision(body.data);
  if (!check.ok) return error(check.status, check.message);
  return json(fictionalHuman(body.data), 201);
};

export const ALL: APIRoute = () => methodNotAllowed('POST');
