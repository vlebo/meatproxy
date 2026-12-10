import { describe, expect, it } from 'vitest';
import { act, createState, LIMITS, loadDemo, provision, trimInstances } from '~/lib/simulation/engine';
import { CURRENT_VERSION, defaultPrefs, importJson, load, migrate, serialize } from '~/lib/storage/schema';

describe('storage', () => {
  it('round-trips state', () => {
    const s = createState(3);
    loadDemo(s, 1_700_000_000_000);
    const r = load(serialize(s, defaultPrefs));
    expect(r.ok).toBe(true);
    expect(r.data.version).toBe(CURRENT_VERSION);
    expect(r.data.sim.instances).toHaveLength(s.instances.length);
  });

  it('starts fresh on missing storage', () => {
    const r = load(null);
    expect(r.ok).toBe(true);
    expect(r.data.sim.instances).toEqual([]);
  });

  it('recovers from corrupted JSON and invalid shapes without throwing', () => {
    for (const bad of ['{not json', '[]', '{"version":2}', '{"version":99,"sim":{}}', 'null']) {
      const r = load(bad);
      expect(r.ok).toBe(false);
      expect(r.data.sim.instances).toEqual([]);
    }
  });

  it('migrates v1 (pre-clusters) data to the current version', () => {
    const s = createState(3);
    loadDemo(s, 1_700_000_000_000);
    const v1 = { version: 1, instances: s.instances, logs: s.logs, paused: true };
    const m = migrate(v1);
    expect(m.version).toBe(2);
    expect(m.sim.clusters).toEqual([]);
    expect(m.prefs.paused).toBe(true);
    expect(m.sim.logSeq).toBeGreaterThan(0);
  });

  it('rejects imports with out-of-range metrics or unknown statuses', () => {
    const s = createState(3);
    loadDemo(s, 1_700_000_000_000);
    const good = JSON.parse(serialize(s, defaultPrefs));
    const bad1 = structuredClone(good);
    bad1.sim.instances[0].metrics.caffeine = 400;
    const bad2 = structuredClone(good);
    bad2.sim.instances[0].status = 'promoted';
    expect(importJson(JSON.stringify(bad1)).ok).toBe(false);
    expect(importJson(JSON.stringify(bad2)).ok).toBe(false);
    expect(importJson('').ok).toBe(false);
    expect(importJson(JSON.stringify(good)).ok).toBe(true);
  });

  it('caps oversized logs on load', () => {
    const s = createState(3);
    const logs = Array.from({ length: 800 }, (_, i) => ({
      id: i + 1,
      t: 1,
      level: 'INFO' as const,
      instanceId: 'x',
      type: 'hr' as const,
      msg: 'm',
    }));
    const r = load(JSON.stringify({ version: 2, sim: { ...s, logs }, prefs: defaultPrefs }));
    expect(r.ok).toBe(true);
    expect(r.data.sim.logs).toHaveLength(500);
    expect(r.data.sim.logs.at(-1)?.id).toBe(800);
  });

  it('survives unlimited instance churn: dead instances are pruned, live ones survive a reload', () => {
    const T = 1_700_000_000_000;
    const s = createState(5);
    const keep = provision(s, { type: 'h2.standard', region: 'eu-west-pub-1', replicas: 5 }, T).created.map((i) => i.id);
    for (let cycle = 0; cycle < 21; cycle++) {
      const r = provision(s, { type: 'h1.micro', region: 'home-office-1', replicas: 10 }, T);
      expect(r.ok).toBe(true);
      for (const i of r.created) act(s, i.id, 'decommission', T);
    }
    expect(s.instances.length).toBeLessThanOrEqual(LIMITS.instances);
    const r = load(serialize(s, defaultPrefs));
    expect(r.ok).toBe(true);
    expect(r.data.sim.instances.map((i) => i.id)).toEqual(expect.arrayContaining(keep));
  });

  it('trims dead instances before live ones, oldest first', () => {
    const mk = (n: number, status: string) => ({ id: `meat-${n}`, status }) as never;
    const list = [mk(1, 'running'), mk(2, 'decommissioned'), mk(3, 'resigned'), mk(4, 'running'), mk(5, 'decommissioned')];
    expect(trimInstances(list, 3).map((i: { id: string }) => i.id)).toEqual(['meat-1', 'meat-4', 'meat-5']);
    expect(trimInstances(list, 5)).toBe(list);
  });

  it('keeps live instances when trimming an oversized stored state on load', () => {
    const s = createState(9);
    const live = provision(s, { type: 'h2.standard', region: 'eu-west-pub-1', replicas: 10 }, 1).created.map((i) => i.id);
    const stored = JSON.parse(serialize(s, defaultPrefs));
    const dead = stored.sim.instances[0];
    for (let n = 0; n < 140; n++) stored.sim.instances.push({ ...dead, id: `meat-d${n}`, status: 'decommissioned' });
    const r = load(JSON.stringify(stored));
    expect(r.ok).toBe(true);
    expect(r.data.sim.instances).toHaveLength(LIMITS.instances);
    expect(r.data.sim.instances.map((i) => i.id)).toEqual(expect.arrayContaining(live));
  });
});

describe('hand-edited imports', () => {
  it('drops duplicate ids and raises a low logSeq', () => {
    const s = createState(3);
    loadDemo(s, 1_700_000_000_000);
    const doc = JSON.parse(serialize(s, defaultPrefs));
    const dup = structuredClone(doc);
    dup.sim.instances.push(dup.sim.instances[0]);
    const d = importJson(JSON.stringify(dup));
    if (!d.ok) throw new Error(d.error);
    expect(d.data.sim.instances.length).toBe(doc.sim.instances.length); // the duplicate is dropped, the rest kept
    const low = structuredClone(doc);
    low.sim.logSeq = 0;
    const r = importJson(JSON.stringify(low));
    if (!r.ok) throw new Error(r.error);
    expect(r.data.sim.logSeq).toBe(Math.max(...doc.sim.logs.map((l: { id: number }) => l.id)));
  });
});
