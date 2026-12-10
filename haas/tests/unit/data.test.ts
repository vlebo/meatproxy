import { describe, expect, it } from 'vitest';
import { families, instances } from '~/data/instances';
import { regions, isRegionId } from '~/data/regions';
import { benchCategories, competitors, scores } from '~/data/benchmarks';
import { errorCodes } from '~/data/error-codes';
import { incidents, serviceHistory, services } from '~/data/incidents';

describe('instance catalog', () => {
  it('has the 12 specified instances with unique ids', () => {
    expect(instances).toHaveLength(12);
    expect(new Set(instances.map((i) => i.id)).size).toBe(12);
  });

  it.each(instances.map((i) => [i.id, i] as const))('%s is valid', (_, i) => {
    expect(i.id).toMatch(/^h\d\.[a-z]+$/);
    expect(families.some((f) => f.id === i.family)).toBe(true);
    expect(i.hourlyPrice).toBeGreaterThanOrEqual(0);
    expect(i.cores).toBe(1);
    for (const r of [i.memoryRating, i.productivity, i.meetingSusceptibility, i.hallucinationRate]) {
      expect(r).toBeGreaterThanOrEqual(0);
      expect(r).toBeLessThanOrEqual(100);
    }
    expect(i.regions.length).toBeGreaterThan(0);
    for (const r of i.regions) {
      expect(isRegionId(r)).toBe(true);
      expect(r).not.toBe('moon-1');
    }
    expect(i.recommendedWorkloads.length).toBeGreaterThan(0);
    expect(i.knownLimitations.length).toBeGreaterThan(0);
  });

  it('keeps the catalog prices', () => {
    const p = Object.fromEntries(instances.map((i) => [i.id, i.hourlyPrice]));
    expect(p).toMatchObject({ 'h1.nano': 0, 'h3.devops': 149.99, 'h4.legacy': 499.99, 'h5.consultant': 1499.99 });
  });
});

describe('other data', () => {
  it('has 9 regions including the unprovisionable moon', () => {
    expect(regions).toHaveLength(9);
    expect(regions.find((r) => r.id === 'moon-1')?.status).toBe('planned');
  });
  it('has a score for every competitor and category', () => {
    for (const c of competitors) for (const b of benchCategories) expect(scores[c.id]?.[b.id]).toBeTypeOf('number');
  });
  it('has unique error codes', () => {
    expect(new Set(errorCodes.map((e) => e.code)).size).toBe(errorCodes.length);
  });
  it('references only known services in incidents', () => {
    for (const i of incidents) for (const s of i.services) expect(services.some((x) => x.id === s)).toBe(true);
  });
  it('generates a stable 90-day history', () => {
    const s = services[0]!;
    expect(serviceHistory(s)).toEqual(serviceHistory(s));
    expect(serviceHistory(s)).toHaveLength(90);
  });
});
