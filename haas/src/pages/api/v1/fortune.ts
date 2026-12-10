import type { APIRoute } from 'astro';
import { fortunes } from '~/data/site';
import { json, methodNotAllowed } from '~/lib/api/respond';

export const prerender = false;

export const GET: APIRoute = () => json({ fortune: fortunes[Math.floor(Math.random() * fortunes.length)], simulated: true });
export const HEAD = GET; // uptime monitors probe with HEAD
export const ALL: APIRoute = () => methodNotAllowed('GET');
