import { describe, expect, it } from 'vitest';
import { compatibilityReport } from '~/lib/careers';

describe('careers compatibility report', () => {
  it('is deterministic and contains the verdict', () => {
    const a = {
      family: 'Compute Optimized',
      caffeine: 'Critical',
      hours: 'Standard (09–17)',
      meetings: 'Low',
      motivation: 'Mortgage',
      excuse: "It's DNS",
    };
    const r = compatibilityReport(a);
    expect(r).toBe(compatibilityReport(a));
    expect(r).toMatch(/Instance type:\s+h3\.devops/);
    expect(r).toMatch(/Suitable for production\.\nUnsuitable for management\./);
  });
});
