import type { APIRoute } from 'astro';
import { regions } from '~/data/regions';
import { json, methodNotAllowed } from '~/lib/api/respond';

export const prerender = false;

export const GET: APIRoute = () => json({ data: regions, count: regions.length, simulated: true });
export const HEAD = GET; // uptime monitors probe with HEAD
export const ALL: APIRoute = () => methodNotAllowed('GET');
