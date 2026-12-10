import { instanceById } from '~/data/instances';
import { addons, planById, pricingModelById } from '~/data/pricing';
import { regionById } from '~/data/regions';
import type { AddonId, PlanId, PricingModelId } from '~/types';

export interface PricingInput {
  instanceId: string;
  replicas: number;
  hoursPerDay: number;
  daysPerMonth: number;
  model: PricingModelId;
  regionId: string;
  addons: Record<AddonId, boolean>;
  plan: PlanId;
}

export interface PricingResult {
  hourlyCompute: number;
  monthlyCompute: number;
  monthlyAddons: number;
  platformFee: number;
  totalMonthly: number;
  annual: number;
  coffeeCupsPerMonth: number;
  cores: number;
  singlePointsOfFailure: string[];
  warnings: string[];
}

export const LIMITS = {
  replicas: { min: 1, max: 1000 },
  hoursPerDay: { min: 0, max: 24 },
  daysPerMonth: { min: 0, max: 31 },
} as const;

export const defaultInput: PricingInput = {
  instanceId: 'h3.devops',
  replicas: 3,
  hoursPerDay: 8,
  daysPerMonth: 21,
  model: 'on-demand',
  regionId: 'eu-west-pub-1',
  addons: { caffeine: true, lunch: false, meetingProtection: false, emotionalSupport: false, excuses: false },
  plan: 'professional',
};

const clampInt = (v: unknown, min: number, max: number, fallback: number): number => {
  const n = typeof v === 'number' ? v : Number(v);
  if (!Number.isFinite(n)) return fallback;
  return Math.min(max, Math.max(min, Math.round(n)));
};

/** Coerces any user-supplied input into a valid one. Never throws. */
export function sanitize(input: Partial<PricingInput>): PricingInput {
  const region = regionById(input.regionId ?? '');
  return {
    instanceId: instanceById(input.instanceId ?? '') ? input.instanceId! : defaultInput.instanceId,
    replicas: clampInt(input.replicas, LIMITS.replicas.min, LIMITS.replicas.max, defaultInput.replicas),
    hoursPerDay: clampInt(input.hoursPerDay, LIMITS.hoursPerDay.min, LIMITS.hoursPerDay.max, defaultInput.hoursPerDay),
    daysPerMonth: clampInt(input.daysPerMonth, LIMITS.daysPerMonth.min, LIMITS.daysPerMonth.max, defaultInput.daysPerMonth),
    model: pricingModelById(input.model ?? '') ? input.model! : defaultInput.model,
    regionId: region && region.status !== 'planned' ? region.id : defaultInput.regionId,
    addons: {
      ...defaultInput.addons,
      ...Object.fromEntries(Object.entries(input.addons ?? {}).map(([k, v]) => [k, v === true])),
    },
    plan: planById(input.plan ?? '') ? input.plan! : defaultInput.plan,
  };
}

const round2 = (n: number) => Math.round(n * 100) / 100;

const SPOF_POOL = [
  'the shared coffee machine',
  'the one person who knows the deploy script',
  'the Wi-Fi password, written on a sticky note',
];

export function calculate(raw: Partial<PricingInput>): PricingResult {
  const input = sanitize(raw);
  const instance = instanceById(input.instanceId)!;
  const model = pricingModelById(input.model)!;
  const region = regionById(input.regionId)!;
  const plan = planById(input.plan)!;
  const { replicas, hoursPerDay, daysPerMonth } = input;

  const rate = instance.hourlyPrice * model.multiplier * region.priceMultiplier;
  const hourlyCompute = rate * replicas;
  const monthlyCompute = hourlyCompute * hoursPerDay * daysPerMonth;

  const monthlyAddons = addons.reduce((sum, a) => {
    if (!input.addons[a.id]) return sum;
    return sum + (a.unit === 'per-instance-day' ? a.price * replicas * daysPerMonth : a.price * replicas);
  }, 0);

  const platformFee = plan.monthlyFee;
  const totalMonthly = monthlyCompute + monthlyAddons + platformFee;

  const warnings: string[] = [];
  if (hoursPerDay > 16) warnings.push('Your infrastructure has contacted HR.');
  else if (hoursPerDay > 10) warnings.push('Thermal throttling expected above 10 hours/day. Output quality will degrade.');
  if (input.model === 'spot') warnings.push('Spot instances may leave for a better offer without notice.');
  if (replicas > 9) warnings.push('Adding more humans to a late project has made the project later.');
  if (instance.id === 'h3.memory' && input.addons.caffeine)
    warnings.push('This instance prefers tea. Managed Caffeine will return 418.');

  const singlePointsOfFailure =
    replicas === 1
      ? ['the human', ...SPOF_POOL.slice(0, 1)]
      : SPOF_POOL.slice(0, Math.min(SPOF_POOL.length, 1 + Math.floor(Math.log10(replicas))));

  return {
    hourlyCompute: round2(hourlyCompute),
    monthlyCompute: round2(monthlyCompute),
    monthlyAddons: round2(monthlyAddons),
    platformFee: round2(platformFee),
    totalMonthly: round2(totalMonthly),
    annual: round2(totalMonthly * 12),
    coffeeCupsPerMonth: Math.round(
      instance.caffeineCupsPerDay * replicas * daysPerMonth * (input.addons.caffeine ? 1.5 : 1) * Math.max(1, hoursPerDay / 8),
    ),
    cores: instance.cores * replicas,
    singlePointsOfFailure,
    warnings,
  };
}

export const usd = (n: number) => n.toLocaleString('en-US', { style: 'currency', currency: 'USD' });

export function summary(raw: Partial<PricingInput>): string {
  const input = sanitize(raw);
  const r = calculate(input);
  const on = Object.entries(input.addons)
    .filter(([, v]) => v)
    .map(([k]) => addons.find((a) => a.id === k)?.name)
    .join(', ');
  return [
    'MEATPROXY COST ESTIMATE (fictional)',
    `Instance:       ${input.instanceId} × ${input.replicas}`,
    `Region:         ${input.regionId}`,
    `Model:          ${input.model}`,
    `Schedule:       ${input.hoursPerDay} h/day × ${input.daysPerMonth} days`,
    `Add-ons:        ${on || 'none'}`,
    `Plan:           ${input.plan}`,
    '',
    `Hourly compute: ${usd(r.hourlyCompute)}`,
    `Monthly compute:${usd(r.monthlyCompute).padStart(12)}`,
    `Add-ons:        ${usd(r.monthlyAddons)}`,
    `Platform fee:   ${usd(r.platformFee)}`,
    `TOTAL / month:  ${usd(r.totalMonthly)}`,
    `TOTAL / year:   ${usd(r.annual)}`,
    `Coffee:         ~${r.coffeeCupsPerMonth} cups/month`,
    ...r.warnings.map((w) => `WARNING: ${w}`),
    '',
    'No money has changed hands.',
  ].join('\n');
}
