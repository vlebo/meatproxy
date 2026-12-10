import { describe, expect, it } from 'vitest';
import { calculate, defaultInput, sanitize, summary } from '~/lib/pricing/calculate';
import { pricingModels } from '~/data/pricing';

const none = { caffeine: false, lunch: false, meetingProtection: false, emotionalSupport: false, excuses: false };
const base = {
  ...defaultInput,
  instanceId: 'h2.standard',
  replicas: 2,
  hoursPerDay: 8,
  daysPerMonth: 20,
  model: 'on-demand' as const,
  regionId: 'eu-west-pub-1',
  addons: none,
  plan: 'free-range' as const,
};

describe('pricing calculator', () => {
  it('computes compute cost as price × replicas × hours × days', () => {
    const r = calculate(base);
    expect(r.hourlyCompute).toBe(49.98);
    expect(r.monthlyCompute).toBe(7996.8);
    expect(r.totalMonthly).toBe(r.monthlyCompute);
    expect(r.annual).toBeCloseTo(r.totalMonthly * 12, 2);
  });

  it.each(pricingModels.map((m) => [m.id, m.multiplier] as const))('applies the %s multiplier (%s)', (model, mult) => {
    expect(calculate({ ...base, model }).monthlyCompute).toBeCloseTo(24.99 * 2 * 8 * 20 * mult, 2);
  });

  it('uses the documented multipliers', () => {
    expect(Object.fromEntries(pricingModels.map((m) => [m.id, m.multiplier]))).toEqual({
      'on-demand': 1,
      'reserved-1y': 0.75,
      'reserved-3y': 0.55,
      spot: 0.25,
      dedicated: 1.5,
    });
  });

  it('applies regional multipliers', () => {
    expect(calculate({ ...base, regionId: 'us-west-garage-1' }).monthlyCompute).toBeCloseTo(24.99 * 2 * 8 * 20 * 2.5, 2);
  });

  it('prices add-ons per instance per day or per month', () => {
    const r = calculate({
      ...base,
      addons: { caffeine: true, lunch: true, meetingProtection: true, emotionalSupport: true, excuses: true },
    });
    // caffeine 6 + lunch 15 per instance-day; 499 + 99 + 49 per instance-month
    expect(r.monthlyAddons).toBe((6 + 15) * 2 * 20 + (499 + 99 + 49) * 2);
  });

  it('adds the platform fee', () => {
    expect(calculate({ ...base, plan: 'professional' }).platformFee).toBe(499);
    expect(calculate({ ...base, plan: 'professional' }).totalMonthly).toBeCloseTo(24.99 * 2 * 8 * 20 + 499, 2);
  });

  it('warns about thermal throttling over 10 hours and HR over 16', () => {
    expect(calculate({ ...base, hoursPerDay: 10 }).warnings.join()).not.toMatch(/throttling|HR/);
    expect(calculate({ ...base, hoursPerDay: 11 }).warnings.join()).toMatch(/Thermal throttling/);
    expect(calculate({ ...base, hoursPerDay: 17 }).warnings).toContain('Your infrastructure has contacted HR.');
  });

  it('never produces invalid numbers from invalid input', () => {
    const s = sanitize({
      ...base,
      replicas: Number.NaN,
      hoursPerDay: 99,
      daysPerMonth: -5,
      instanceId: 'nope',
      regionId: 'moon-1',
    });
    expect(s).toMatchObject({
      replicas: defaultInput.replicas,
      hoursPerDay: 24,
      daysPerMonth: 0,
      instanceId: defaultInput.instanceId,
      regionId: defaultInput.regionId,
    });
    const r = calculate({ replicas: 'abc' as unknown as number, hoursPerDay: Infinity });
    for (const v of [r.hourlyCompute, r.monthlyCompute, r.totalMonthly, r.annual]) expect(Number.isFinite(v)).toBe(true);
  });

  it('rounds fractional replicas and rejects the planned moon region', () => {
    expect(sanitize({ replicas: 2.6 }).replicas).toBe(3);
    expect(sanitize({ regionId: 'moon-1' }).regionId).toBe('eu-west-pub-1');
  });

  it('builds a copyable summary', () => {
    expect(summary(base)).toMatch(/MEATPROXY COST ESTIMATE[\s\S]*TOTAL \/ month/);
  });
});
