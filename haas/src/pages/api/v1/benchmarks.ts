import type { APIRoute } from 'astro';
import { benchCategories, competitors, overall, scores } from '~/data/benchmarks';
import { json, methodNotAllowed } from '~/lib/api/respond';

export const prerender = false;

export const GET: APIRoute = () =>
  json({
    benchmark: 'MeatBench v1.0',
    fictional: true,
    categories: benchCategories,
    results: competitors
      .map((c) => ({ competitor: c.id, name: c.name, overall: overall(c.id), scores: scores[c.id] }))
      .sort((a, b) => b.overall - a.overall),
    simulated: true,
  });

export const HEAD = GET; // uptime monitors probe with HEAD
export const ALL: APIRoute = () => methodNotAllowed('GET');
