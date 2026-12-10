import type { APIRoute } from 'astro';
import { addons, plans, pricingModels } from '~/data/pricing';
import { regions } from '~/data/regions';
import { instances } from '~/data/instances';
import { json, methodNotAllowed } from '~/lib/api/respond';

export const prerender = false;

export const GET: APIRoute = () =>
  json({
    currency: 'USD',
    fictional: true,
    instances: instances.map((i) => ({ id: i.id, name: i.name, hourly_price: i.hourlyPrice })),
    pricing_models: pricingModels,
    region_multipliers: Object.fromEntries(regions.map((r) => [r.id, r.priceMultiplier])),
    addons,
    plans,
    simulated: true,
  });

export const HEAD = GET; // uptime monitors probe with HEAD
export const ALL: APIRoute = () => methodNotAllowed('GET');
