import type { APIRoute } from 'astro';
import { error } from '~/lib/api/respond';

export const prerender = false;

export const ALL: APIRoute = ({ url }) => error(404, `No such endpoint: ${url.pathname.slice(0, 80)}. See /api/v1 for the list.`);
