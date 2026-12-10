import { describe, expect, it } from 'vitest';
import {
  act,
  clone,
  createCluster,
  createState,
  LIMITS,
  loadDemo,
  managementOverhead,
  provision,
  tick,
  totalAccrued,
  type SimInstance,
} from '~/lib/simulation/engine';
import { ACTIONS, STATUSES, TRANSITIONS, availableActions, canTransition } from '~/lib/simulation/machine';
import { mulberry32 } from '~/lib/simulation/rng';

const T = 1_700_000_000_000;
const fresh = (type = 'h2.standard') => {
  const s = createState(1);
  const r = provision(s, { type, region: 'eu-west-pub-1' }, T);
  return { s, i: r.instance! };
};
const runTicks = (s: ReturnType<typeof createState>, n: number) => {
  for (let k = 0; k < n; k++) tick(s, T + k);
};
const inBounds = (i: SimInstance) => Object.values(i.metrics).every((v) => v >= 0 && v <= 100);

describe('state machine', () => {
  it('defines a transition table entry for every action', () => {
    for (const a of ACTIONS) expect(TRANSITIONS[a]).toBeDefined();
  });
  it('only targets known statuses', () => {
    for (const a of ACTIONS) for (const to of Object.values(TRANSITIONS[a])) expect(STATUSES).toContain(to);
  });
  it('allows nothing but decommission from resigned, and nothing from decommissioned', () => {
    expect(availableActions('resigned')).toEqual(['decommission']);
    expect(availableActions('decommissioned')).toEqual([]);
  });
  it('rejects invalid transitions', () => {
    expect(canTransition('wake', 'running')).toBe(false);
    expect(canTransition('recall', 'running')).toBe(false);
    expect(canTransition('cancelMeeting', 'meeting')).toBe(true);
  });
});

describe('simulation engine', () => {
  it('provisions into "provisioning" and boots to "running" after ticks', () => {
    const { s, i } = fresh();
    expect(i.status).toBe('provisioning');
    runTicks(s, 2);
    expect(i.status).toBe('running');
    expect(s.logs.some((l) => l.msg.includes('initialized'))).toBe(true);
  });

  it('is deterministic for the same seed', () => {
    const a = createState(7);
    const b = createState(7);
    for (const s of [a, b]) {
      loadDemo(s, T);
      runTicks(s, 50);
    }
    expect(JSON.stringify(a)).toBe(JSON.stringify(b));
  });

  it('refuses the moon and unknown types', () => {
    const s = createState();
    expect(provision(s, { type: 'h2.standard', region: 'moon-1' }, T).ok).toBe(false);
    expect(provision(s, { type: 'h9.robot', region: 'eu-west-pub-1' }, T).ok).toBe(false);
  });

  it('coffee raises caffeine; meetings reduce motivation and productivity', () => {
    const { s, i } = fresh();
    runTicks(s, 2);
    const before = i.metrics.caffeine;
    expect(act(s, i.id, 'coffee', T).ok).toBe(true);
    expect(i.metrics.caffeine).toBeGreaterThan(before);
    const prodRunning = i.metrics.productivity;
    const mot = i.metrics.motivation;
    act(s, i.id, 'meeting', T);
    expect(i.status).toBe('meeting');
    expect(i.metrics.motivation).toBeLessThan(mot);
    expect(i.metrics.productivity).toBeLessThan(prodRunning);
    act(s, i.id, 'cancelMeeting', T);
    expect(i.status).toBe('running');
  });

  it('sleep restores energy and lowers stress, then wakes automatically', () => {
    const { s, i } = fresh();
    runTicks(s, 2);
    i.metrics.energy = 20;
    i.metrics.stress = 60;
    act(s, i.id, 'sleep', T);
    runTicks(s, 3);
    expect(i.metrics.energy).toBeGreaterThan(20);
    expect(i.metrics.stress).toBeLessThan(60);
    runTicks(s, 20);
    expect(i.status).toBe('running');
  });

  it('feeding reduces hunger and starts a lunch window', () => {
    const { s, i } = fresh();
    runTicks(s, 2);
    i.metrics.hunger = 90;
    act(s, i.id, 'feed', T);
    expect(i.status).toBe('lunch');
    expect(i.metrics.hunger).toBeLessThan(90);
  });

  it('excessive stress burns an instance out, which can lead to resignation', () => {
    const { s, i } = fresh();
    runTicks(s, 2);
    i.metrics.stress = 96;
    runTicks(s, 1);
    expect(i.status).toBe('burned_out');
    runTicks(s, 300);
    expect(i.status).toBe('resigned');
    expect(s.logs.some((l) => l.msg.includes('resigned'))).toBe(true);
  });

  it('refuses coffee to caffeine-free instances and meetings when disabled', () => {
    const s = createState();
    const i = provision(s, { type: 'h2.standard', region: 'eu-west-pub-1', caffeine: false, meetings: false }, T).instance!;
    runTicks(s, 2);
    expect(act(s, i.id, 'coffee', T).ok).toBe(false);
    expect(act(s, i.id, 'meeting', T).ok).toBe(false);
  });

  it('keeps every metric within 0–100 under random abuse', () => {
    const s = createState(99);
    loadDemo(s, T);
    // Seeded random actions per instance; decommission is left out so the fleet survives all 500 rounds.
    const rnd = mulberry32(5);
    const pool = ACTIONS.filter((a) => a !== 'decommission');
    const done = new Set<string>();
    for (let k = 0; k < 500; k++) {
      for (const i of s.instances) {
        const a = pool[Math.floor(rnd() * pool.length)]!;
        if (act(s, i.id, a, T).ok) done.add(a);
      }
      tick(s, T + k);
    }
    expect(done).toContain('coffee'); // the abuse really reached the metric-changing actions
    expect(done).toContain('feed');
    expect(s.instances.every(inBounds)).toBe(true);
    expect(s.logs.length).toBeLessThanOrEqual(LIMITS.logs);
  });

  it('enforces the instance limit', () => {
    const s = createState();
    for (let k = 0; k < 10; k++) provision(s, { type: 'h1.micro', region: 'home-office-1', replicas: 10 }, T);
    expect(provision(s, { type: 'h1.micro', region: 'home-office-1' }, T).ok).toBe(false);
  });

  it('clones configuration', () => {
    const { s, i } = fresh();
    const r = clone(s, i.id, T);
    expect(r.ok).toBe(true);
    expect(r.instance?.type).toBe(i.type);
    expect(r.instance?.name).toBe(`${i.name}-clone`);
  });
});

describe('clusters', () => {
  it('creates desired replicas and replaces terminated members', () => {
    const s = createState();
    const r = createCluster(
      s,
      {
        name: 'daves',
        region: 'eu-west-pub-1',
        family: 'general',
        desired: 3,
        autoscaling: false,
        min: 1,
        max: 5,
        threshold: 40,
      },
      T,
    );
    expect(r.ok).toBe(true);
    const members = () =>
      s.instances.filter((i) => i.clusterId === r.cluster!.id && i.status !== 'decommissioned' && i.status !== 'resigned');
    expect(members()).toHaveLength(3);
    act(s, members()[0]!.id, 'decommission', T);
    expect(members()).toHaveLength(2);
    runTicks(s, 1);
    expect(members()).toHaveLength(3);
  });

  it('creates an empty cluster when desired is 0', () => {
    const s = createState();
    const r = createCluster(
      s,
      { name: 'idle', region: 'eu-west-pub-1', family: 'general', desired: 0, autoscaling: false, min: 0, max: 3, threshold: 40 },
      T,
    );
    expect(r.ok).toBe(true);
    expect(s.instances.filter((i) => i.clusterId === r.cluster!.id)).toHaveLength(0);
  });

  it('logs a failed replacement as a warning, not as provisioned', () => {
    const s = createState();
    const c = createCluster(
      s,
      { name: 'full', region: 'eu-west-pub-1', family: 'general', desired: 1, autoscaling: false, min: 1, max: 1, threshold: 40 },
      T,
    ).cluster!;
    const member = s.instances.find((i) => i.clusterId === c.id)!;
    act(s, member.id, 'decommission', T);
    while (provision(s, { type: 'h1.micro', region: 'home-office-1' }, T).ok); // fill to the service limit
    const before = s.logs.length;
    runTicks(s, 1);
    const clusterLogs = s.logs.slice(before).filter((l) => l.instanceId === c.id);
    expect(clusterLogs.some((l) => l.level === 'WARN' && l.msg.startsWith('replacement failed'))).toBe(true);
    expect(clusterLogs.some((l) => l.msg.includes('replacement instance provisioned'))).toBe(false);
  });

  it('clamps min/max/desired', () => {
    const s = createState();
    const c = createCluster(
      s,
      { name: 'x', region: 'eu-west-pub-1', family: 'general', desired: 50, autoscaling: true, min: 4, max: 2, threshold: 400 },
      T,
    ).cluster!;
    expect(c.max).toBeGreaterThanOrEqual(c.min);
    expect(c.desired).toBeLessThanOrEqual(c.max);
    expect(c.threshold).toBe(100);
  });

  it('grows management overhead with size', () => {
    expect(managementOverhead(1)).toBe(0);
    expect(managementOverhead(3)).toBeLessThan(managementOverhead(10));
  });
});

describe('billing', () => {
  it('keeps what trimmed instances cost on the bill', () => {
    const s = createState(7);
    for (let k = 0; k < LIMITS.instances; k++) provision(s, { type: 'h5.consultant', region: 'eu-west-pub-1' }, T);
    for (let k = 0; k < 50; k++) tick(s, T + k);
    for (const i of s.instances.slice(0, 10)) act(s, i.id, 'decommission', T);
    const before = totalAccrued(s);
    expect(before).toBeGreaterThan(0);
    provision(s, { type: 'h1.nano', region: 'eu-west-pub-1' }, T);
    expect(s.instances.length).toBeLessThanOrEqual(LIMITS.instances);
    expect(totalAccrued(s)).toBeGreaterThanOrEqual(before);
  });
});
