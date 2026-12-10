import type { APIRoute } from 'astro';
import { incidents, services, statusLabels } from '~/data/incidents';
import { json, methodNotAllowed } from '~/lib/api/respond';

export const prerender = false;

export const GET: APIRoute = () =>
  json({
    overall: 'Some humans operational',
    services: services.map((s) => ({ ...s, status_label: statusLabels[s.status] })),
    incidents: incidents.slice(0, 5),
    simulated: true,
  });

export const HEAD = GET; // uptime monitors probe with HEAD
export const ALL: APIRoute = () => methodNotAllowed('GET');
