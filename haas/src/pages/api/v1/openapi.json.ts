// Built from SITE_URL: Astro does not trust the request Host header, so url.origin is the bind address.
import { BASE } from '~/lib/url';
import type { APIRoute } from 'astro';
import { json, methodNotAllowed } from '~/lib/api/respond';
import { openapi } from '~/lib/api/openapi';

export const prerender = false;

export const GET: APIRoute = ({ site, url }) =>
  json(openapi((site ?? url).origin + BASE), 200, { 'Cache-Control': 'public, max-age=300' });
export const HEAD = GET; // uptime monitors probe with HEAD
export const ALL: APIRoute = () => methodNotAllowed('GET');
