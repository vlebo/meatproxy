import type { APIRoute } from 'astro';
import { json, methodNotAllowed } from '~/lib/api/respond';

export const prerender = false;

const started = Date.now();

export const GET: APIRoute = () =>
  json({
    status: 'ok',
    humans: 'mostly',
    caffeine: 'insufficient',
    uptime_seconds: Math.floor((Date.now() - started) / 1000),
    simulated: true,
  });

export const HEAD = GET; // uptime monitors probe with HEAD
export const ALL: APIRoute = () => methodNotAllowed('GET');
