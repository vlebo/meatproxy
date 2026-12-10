import { instanceById } from '~/data/instances';
import { regionById } from '~/data/regions';
import type { InstanceFamily } from '~/types';
import { isActive, nextStatus, STATUS_LABEL, type InstanceAction, type InstanceStatus } from './machine';
import { nextRandom } from './rng';

/** One tick = 5 simulated minutes. */
export const TICK_MINUTES = 5;
export const LIMITS = { instances: 100, clusters: 20, logs: 500 } as const;

export const MOTIVATION_SOURCES = ['financial', 'fear', 'passion', 'coffee', 'mortgage', 'spite', 'undefined'] as const;
export type MotivationSource = (typeof MOTIVATION_SOURCES)[number];

export interface Metrics {
  brain: number;
  memory: number;
  caffeine: number;
  motivation: number;
  productivity: number;
  stress: number;
  hunger: number;
  meetingLoad: number;
  energy: number;
  mood: number;
}

export interface SimInstance {
  id: string;
  name: string;
  type: string;
  region: string;
  status: InstanceStatus;
  metrics: Metrics;
  workload: number;
  timer: number;
  meetingsToday: number;
  uptimeTicks: number;
  createdAt: number;
  tags: string[];
  config: { caffeine: boolean; remote: boolean; meetings: boolean; motivation: MotivationSource };
  clusterId?: string | undefined;
}

export interface SimCluster {
  id: string;
  name: string;
  region: string;
  family: InstanceFamily;
  desired: number;
  autoscaling: boolean;
  min: number;
  max: number;
  threshold: number;
  cooldown: number;
  createdAt: number;
}

export type LogLevel = 'INFO' | 'WARN' | 'ERROR';
export type LogType = 'lifecycle' | 'caffeine' | 'meeting' | 'workload' | 'hr' | 'cluster' | 'nutrition';

export interface LogEntry {
  id: number;
  t: number;
  level: LogLevel;
  instanceId: string;
  type: LogType;
  msg: string;
}

export interface SimState {
  instances: SimInstance[];
  clusters: SimCluster[];
  logs: LogEntry[];
  rng: number;
  tick: number;
  logSeq: number;
  /** Cost accrued by instances trimmed from the list, so billing never goes down. */
  retiredCost: number;
}

export interface ActionResult {
  ok: boolean;
  message: string;
  instance?: SimInstance;
}

export const createState = (seed = 42): SimState => ({
  instances: [],
  clusters: [],
  logs: [],
  rng: seed >>> 0,
  tick: 0,
  logSeq: 0,
  retiredCost: 0,
});

const clamp = (n: number) => Math.max(0, Math.min(100, Math.round(n * 10) / 10));

function rand(state: SimState): number {
  const [v, next] = nextRandom(state.rng);
  state.rng = next;
  return v;
}

function hexId(state: SimState, prefix: string): string {
  let id: string;
  do
    id = `${prefix}-${Math.floor(rand(state) * 0xffff)
      .toString(16)
      .padStart(4, '0')}`;
  while (state.instances.some((i) => i.id === id) || state.clusters.some((c) => c.id === id));
  return id;
}

export function log(state: SimState, now: number, level: LogLevel, instanceId: string, type: LogType, msg: string) {
  state.logs.push({ id: ++state.logSeq, t: now, level, instanceId, type, msg });
  if (state.logs.length > LIMITS.logs) state.logs.splice(0, state.logs.length - LIMITS.logs);
}

export const activeInstances = (state: SimState) => state.instances.filter((i) => isActive(i.status));

/**
 * Keeps an instance list within the service limit without losing live instances: drops the oldest
 * decommissioned/resigned entries first, and only then the oldest of the rest. Never consumes randomness.
 */
export function trimInstances(list: SimInstance[], limit: number = LIMITS.instances): SimInstance[] {
  let excess = list.length - limit;
  if (excess <= 0) return list;
  const kept = list.filter((i) => isActive(i.status) || excess-- <= 0);
  return kept.length > limit ? kept.slice(-limit) : kept;
}

/** trimInstances for a whole state: what the dropped instances cost stays on the bill. */
export function trimState(state: Pick<SimState, 'instances' | 'retiredCost'>): void {
  const kept = trimInstances(state.instances);
  if (kept === state.instances) return;
  for (const i of state.instances) if (!kept.includes(i)) state.retiredCost += accruedCost(i);
  state.instances = kept;
}

/* ---------- productivity model ---------- */

export function computeProductivity(inst: SimInstance): number {
  const base = instanceById(inst.type)?.productivity ?? 50;
  const statusFactor: Partial<Record<InstanceStatus, number>> = {
    running: 1,
    procrastinating: 0.1,
    meeting: 0.17,
    awaiting_coffee: 0.3,
  };
  const f = statusFactor[inst.status] ?? 0;
  if (f === 0) return 0;
  const m = inst.metrics;
  const caffeine = inst.config.caffeine ? 0.6 + m.caffeine / 250 : 0.85;
  const motivation = 0.4 + m.motivation / 166;
  const stress = 1 - Math.max(0, m.stress - 70) / 60;
  const hunger = 1 - m.hunger / 250;
  const energy = 0.5 + m.energy / 200;
  const throttle = inst.workload > 80 ? 0.6 : 1; // thermal throttling
  return clamp(base * f * caffeine * motivation * stress * hunger * energy * throttle * 1.3);
}

const computeMood = (m: Metrics) => clamp(70 - m.stress * 0.5 - m.hunger * 0.3 + m.motivation * 0.3 + (m.energy - 50) * 0.2);

function refresh(inst: SimInstance) {
  const m = inst.metrics;
  m.productivity = computeProductivity(inst);
  m.mood = computeMood(m);
  m.meetingLoad = inst.status === 'meeting' ? 100 : clamp(inst.meetingsToday * 15);
  m.brain =
    isActive(inst.status) && inst.status !== 'sleeping'
      ? clamp(15 + inst.workload * 0.6 + (inst.status === 'meeting' ? 5 : 0))
      : 0;
}

/* ---------- provisioning ---------- */

export interface ProvisionInput {
  name?: string;
  type: string;
  region: string;
  replicas?: number;
  caffeine?: boolean;
  remote?: boolean;
  meetings?: boolean;
  motivation?: MotivationSource;
  tags?: string[];
  clusterId?: string | undefined;
}

export function provision(state: SimState, input: ProvisionInput, now: number): ActionResult & { created: SimInstance[] } {
  const type = instanceById(input.type);
  if (!type) return { ok: false, message: `Unknown instance type "${input.type}".`, created: [] };
  const region = regionById(input.region);
  if (!region) return { ok: false, message: `Unknown region "${input.region}".`, created: [] };
  if (region.status === 'planned') return { ok: false, message: `${region.name}: ${region.limitations.join(' ')}`, created: [] };
  const replicas = Math.max(1, Math.min(10, Math.floor(input.replicas ?? 1)));
  if (activeInstances(state).length + replicas > LIMITS.instances)
    return { ok: false, message: `Service limit reached: ${LIMITS.instances} instances. Even we have limits.`, created: [] };

  const created: SimInstance[] = [];
  for (let r = 0; r < replicas; r++) {
    const id = hexId(state, 'meat');
    const base = (input.name?.trim() || type.name.toLowerCase().replace(/\s+/g, '-')).slice(0, 40);
    const inst: SimInstance = {
      id,
      name: replicas > 1 ? `${base}-${r + 1}` : base,
      type: type.id,
      region: region.id,
      status: 'provisioning',
      metrics: {
        brain: 0,
        memory: clamp(20 + rand(state) * 20),
        caffeine: clamp(40 + rand(state) * 30),
        motivation: clamp(60 + rand(state) * 30),
        productivity: 0,
        stress: clamp(10 + rand(state) * 20),
        hunger: clamp(rand(state) * 30),
        meetingLoad: 0,
        energy: clamp(70 + rand(state) * 30),
        mood: 0,
      },
      workload: 0,
      timer: 2,
      meetingsToday: 0,
      uptimeTicks: 0,
      createdAt: now,
      tags: (input.tags ?? [])
        .map((t) => t.trim().slice(0, 24))
        .filter(Boolean)
        .slice(0, 8),
      config: {
        caffeine: input.caffeine ?? true,
        remote: input.remote ?? false,
        meetings: input.meetings ?? true,
        motivation: input.motivation ?? 'undefined',
      },
      ...(input.clusterId ? { clusterId: input.clusterId } : {}),
    };
    refresh(inst);
    state.instances.push(inst);
    created.push(inst);
    log(state, now, 'INFO', id, 'lifecycle', `${id} provisioning (${type.id}, ${region.id})`);
    if (inst.config.remote) log(state, now, 'WARN', id, 'hr', 'human has requested remote work');
  }
  // Dead instances are never removed otherwise; past the stored-state limit a reload would discard everything.
  trimState(state);
  return {
    ok: true,
    message: `Provisioned ${replicas} instance${replicas > 1 ? 's' : ''}.`,
    created,
    ...(created[0] ? { instance: created[0] } : {}),
  };
}

export function clone(state: SimState, id: string, now: number): ActionResult {
  const src = state.instances.find((i) => i.id === id);
  if (!src) return { ok: false, message: `Instance ${id} not found. It may have gone for coffee.` };
  const r = provision(
    state,
    { ...src.config, name: `${src.name}-clone`, type: src.type, region: src.region, tags: src.tags },
    now,
  );
  if (r.ok && r.instance)
    log(state, now, 'INFO', r.instance.id, 'lifecycle', `configuration cloned from ${src.id}. Personality not included.`);
  return r;
}

/* ---------- actions ---------- */

export function act(state: SimState, id: string, action: InstanceAction, now: number): ActionResult {
  const inst = state.instances.find((i) => i.id === id);
  if (!inst) return { ok: false, message: `Instance ${id} not found. It may have gone for coffee.` };
  const to = nextStatus(action, inst.status);
  if (!to)
    return {
      ok: false,
      message: `Cannot ${action} an instance that is ${STATUS_LABEL[inst.status].toLowerCase()}.`,
      instance: inst,
    };

  const m = inst.metrics;
  const L = (level: LogLevel, type: LogType, msg: string) => log(state, now, level, inst.id, type, msg);

  switch (action) {
    case 'coffee':
      if (!inst.config.caffeine) return { ok: false, message: 'This instance is configured caffeine-free.', instance: inst };
      if (inst.type === 'h3.memory') {
        m.caffeine = clamp(m.caffeine + 10);
        L('WARN', 'caffeine', '418: human prefers tea. Partial refuel applied.');
      } else {
        m.caffeine = clamp(m.caffeine + 35);
        m.motivation = clamp(m.motivation + 5);
        m.stress = clamp(m.stress + 4);
        L('INFO', 'caffeine', 'caffeine injected');
      }
      break;
    case 'feed':
      m.hunger = clamp(m.hunger - 60);
      m.energy = clamp(m.energy + 10);
      if (to === 'lunch') inst.timer = 3;
      L('INFO', 'nutrition', to === 'lunch' ? 'lunch maintenance window started' : 'snack consumed');
      break;
    case 'assign':
      inst.workload = clamp(inst.workload + 30);
      m.stress = clamp(m.stress + 6);
      m.motivation = clamp(m.motivation - 2);
      L('INFO', 'workload', `workload assigned (queue ${Math.round(inst.workload)}%)`);
      if (inst.workload > 80) L('WARN', 'workload', 'thermal throttling engaged');
      break;
    case 'meeting':
      if (!inst.config.meetings)
        return { ok: false, message: 'Meetings are disabled for this instance. Meeting Protection™ is working.', instance: inst };
      inst.meetingsToday = Math.min(1000, inst.meetingsToday + 1); // the saved-state schema's bound
      inst.timer = 6;
      m.motivation = clamp(m.motivation - 4 * inst.meetingsToday);
      L('WARN', 'meeting', 'calendar invitation detected');
      L('WARN', 'meeting', 'productivity reduced by 83%');
      break;
    case 'cancelMeeting':
      m.motivation = clamp(m.motivation + 8);
      L('INFO', 'meeting', 'meeting cancelled. Morale improved.');
      break;
    case 'sleep':
      L('INFO', 'lifecycle', 'scheduled maintenance started (sleep)');
      break;
    case 'wake':
      if (m.energy < 40) {
        m.stress = clamp(m.stress + 10);
        L('WARN', 'lifecycle', 'woken before maintenance completed. Instance is grumpy.');
      } else L('INFO', 'lifecycle', 'instance woke up');
      inst.meetingsToday = 0;
      break;
    case 'reboot':
      inst.timer = 2;
      inst.workload = 0;
      m.stress = clamp(m.stress * 0.7);
      L('INFO', 'lifecycle', 'reboot requested. Have you tried turning it off and on again?');
      break;
    case 'holiday':
      inst.timer = 24;
      L('INFO', 'hr', 'annual leave approved. Out-of-office reply enabled.');
      break;
    case 'recall':
      m.stress = clamp(m.stress + 20);
      m.motivation = clamp(m.motivation - 15);
      L('WARN', 'hr', 'recalled from holiday. Human will remember this.');
      break;
    case 'decommission':
      inst.workload = 0;
      L('INFO', 'lifecycle', `${inst.id} decommissioned. Farewell cake served.`);
      break;
  }
  inst.status = to;
  refresh(inst);
  return { ok: true, message: `${inst.id}: ${STATUS_LABEL[to]}`, instance: inst };
}

/* ---------- time ---------- */

function tickInstance(state: SimState, inst: SimInstance, now: number) {
  if (!isActive(inst.status)) return;
  const m = inst.metrics;
  const L = (level: LogLevel, type: LogType, msg: string) => log(state, now, level, inst.id, type, msg);
  const prev = inst.status;
  inst.uptimeTicks += 1;

  if (inst.status !== 'sleeping') m.caffeine = clamp(m.caffeine - 2);
  m.hunger = clamp(m.hunger + (inst.status === 'sleeping' ? 0.5 : 1.5));

  switch (inst.status) {
    case 'provisioning':
      if (--inst.timer <= 0) {
        inst.status = 'running';
        L('INFO', 'lifecycle', `${inst.id} initialized`);
      }
      break;
    case 'running': {
      m.energy = clamp(m.energy - 1.5);
      if (inst.workload > 0) {
        inst.workload = clamp(inst.workload - Math.max(1, m.productivity / 15));
        m.stress = clamp(m.stress + (inst.workload > 80 ? 3 : 1));
        m.memory = clamp(m.memory + 0.8);
      } else m.stress = clamp(m.stress - 0.5);
      if (m.stress >= 95) {
        inst.status = 'burned_out';
        L('ERROR', 'hr', 'thermal limit exceeded: instance burned out');
      } else if (inst.config.caffeine && m.caffeine < 10) {
        inst.status = 'awaiting_coffee';
        L('WARN', 'caffeine', 'caffeine level critical. Awaiting coffee.');
      } else if (m.motivation < 30 && rand(state) < 0.25) {
        inst.status = 'procrastinating';
        L('INFO', 'workload', 'instance is researching an unrelated topic');
      } else if (rand(state) < 0.01) L('INFO', 'hr', 'human requested a raise');
      break;
    }
    case 'procrastinating':
      m.energy = clamp(m.energy - 0.5);
      m.stress = clamp(m.stress - 0.3);
      m.motivation = clamp(m.motivation + 1.5);
      if (m.motivation >= 30 && rand(state) < 0.3) {
        inst.status = 'running';
        L('INFO', 'workload', 'instance resumed work after a short video');
      }
      break;
    case 'awaiting_coffee':
      m.motivation = clamp(m.motivation - 0.5);
      m.stress = clamp(m.stress + 0.3);
      break;
    case 'meeting':
      m.energy = clamp(m.energy - 1);
      m.motivation = clamp(m.motivation - 1.5);
      m.stress = clamp(m.stress + 0.8);
      if (--inst.timer <= 0) {
        inst.status = 'running';
        L('INFO', 'meeting', 'meeting completed');
        if (inst.config.meetings && rand(state) < 0.3) L('WARN', 'meeting', 'follow-up meeting scheduled');
      }
      break;
    case 'lunch':
      m.hunger = clamp(m.hunger - 15);
      m.energy = clamp(m.energy + 2);
      if (--inst.timer <= 0) {
        inst.status = 'running';
        L('INFO', 'nutrition', 'lunch completed. Post-lunch dip expected.');
      }
      break;
    case 'sleeping':
      m.energy = clamp(m.energy + 6);
      m.stress = clamp(m.stress - 3);
      m.memory = clamp(m.memory - 5);
      if (m.energy >= 100) {
        inst.status = 'running';
        inst.meetingsToday = 0;
        L('INFO', 'lifecycle', 'maintenance complete. Instance awake.');
      }
      break;
    case 'leave':
      m.stress = clamp(m.stress - 4);
      m.motivation = clamp(m.motivation + 2);
      m.energy = clamp(m.energy + 3);
      if (--inst.timer <= 0) {
        inst.status = 'running';
        L('INFO', 'hr', 'returned from holiday. 2,413 unread emails.');
      }
      break;
    case 'burned_out':
      m.motivation = clamp(m.motivation - 1);
      if (m.stress >= 90 && rand(state) < 0.08) {
        inst.status = 'resigned';
        inst.workload = 0;
        L('ERROR', 'hr', 'unexpected instance termination: human resigned. Exit interview scheduled.');
      }
      break;
    default:
      break;
  }
  if (prev !== inst.status && inst.status === 'running') inst.timer = 0;
  refresh(inst);
}

const FAMILY_DEFAULT_TYPE: Record<InstanceFamily, string> = {
  general: 'h2.standard',
  compute: 'h3.compute',
  memory: 'h3.memory',
  caffeine: 'h2.caffeine',
  management: 'h5.executive',
  legacy: 'h4.legacy',
  creative: 'h2.creative',
  spot: 'h1.nano',
};

export const clusterMembers = (state: SimState, clusterId: string) =>
  state.instances.filter((i) => i.clusterId === clusterId && isActive(i.status));

function tickCluster(state: SimState, c: SimCluster, now: number) {
  const members = clusterMembers(state, c.id);
  if (c.cooldown > 0) c.cooldown -= 1;
  if (members.length < c.desired && c.cooldown === 0) {
    const r = provision(state, { type: FAMILY_DEFAULT_TYPE[c.family], region: c.region, clusterId: c.id, name: c.name }, now);
    if (r.ok) log(state, now, 'INFO', c.id, 'cluster', 'replacement instance provisioned to meet desired replicas');
    else log(state, now, 'WARN', c.id, 'cluster', `replacement failed: ${r.message}`);
    c.cooldown = 2;
    return;
  }
  if (!c.autoscaling || c.cooldown > 0 || members.length === 0) return;
  const avg = members.reduce((s, i) => s + i.metrics.productivity, 0) / members.length;
  if (avg < c.threshold && c.desired < c.max) {
    c.desired += 1;
    c.cooldown = 6;
    log(
      state,
      now,
      'WARN',
      c.id,
      'cluster',
      `autoscaling up to ${c.desired}. Adding more humans to a late project has made the project later.`,
    );
  } else if (avg > c.threshold + 25 && c.desired > c.min) {
    c.desired -= 1;
    c.cooldown = 6;
    const victim = members[members.length - 1]!;
    act(state, victim.id, 'decommission', now);
    log(state, now, 'INFO', c.id, 'cluster', `autoscaling down to ${c.desired}`);
  }
}

export function tick(state: SimState, now: number) {
  state.tick += 1;
  for (const inst of state.instances) tickInstance(state, inst, now);
  for (const c of state.clusters) tickCluster(state, c, now);
}

/* ---------- clusters ---------- */

export interface ClusterInput {
  name: string;
  region: string;
  family: InstanceFamily;
  desired: number;
  autoscaling: boolean;
  min: number;
  max: number;
  threshold: number;
}

export function createCluster(state: SimState, input: ClusterInput, now: number): ActionResult & { cluster?: SimCluster } {
  if (state.clusters.length >= LIMITS.clusters)
    return { ok: false, message: `Service limit reached: ${LIMITS.clusters} clusters.` };
  const region = regionById(input.region);
  if (!region || region.status === 'planned') return { ok: false, message: 'Region unavailable for clusters.' };
  if (!(input.family in FAMILY_DEFAULT_TYPE)) return { ok: false, message: 'Unknown instance family.' };
  const min = Math.max(0, Math.min(10, Math.floor(input.min)));
  const max = Math.max(min, Math.min(10, Math.floor(input.max)));
  const desired = Math.max(min, Math.min(max, Math.floor(input.desired)));
  const cluster: SimCluster = {
    id: hexId(state, 'cluster'),
    name: (input.name.trim() || 'meat-cluster').slice(0, 40),
    region: region.id,
    family: input.family,
    desired,
    autoscaling: input.autoscaling,
    min,
    max,
    threshold: Math.max(0, Math.min(100, Math.floor(input.threshold))),
    cooldown: 0,
    createdAt: now,
  };
  if (desired > 0) {
    // provision() clamps replicas to at least 1, so a zero-replica cluster must skip it.
    const r = provision(
      state,
      {
        type: FAMILY_DEFAULT_TYPE[cluster.family],
        region: cluster.region,
        replicas: desired,
        clusterId: cluster.id,
        name: cluster.name,
      },
      now,
    );
    if (!r.ok) return { ok: false, message: r.message };
  }
  state.clusters.push(cluster);
  log(state, now, 'INFO', cluster.id, 'cluster', `cluster created with ${desired} replicas`);
  return { ok: true, message: `Cluster ${cluster.name} created.`, cluster };
}

export function deleteCluster(state: SimState, id: string, now: number): ActionResult {
  const c = state.clusters.find((x) => x.id === id);
  if (!c) return { ok: false, message: `Cluster ${id} not found.` };
  for (const m of clusterMembers(state, id)) act(state, m.id, 'decommission', now);
  state.clusters = state.clusters.filter((x) => x.id !== id);
  log(state, now, 'INFO', id, 'cluster', 'cluster deleted');
  return { ok: true, message: `Cluster ${c.name} deleted.` };
}

/** Communication paths grow as n(n-1)/2; overhead is the share of time spent on them. */
export const managementOverhead = (n: number): number =>
  n <= 1 ? 0 : Math.round(Math.min(95, ((n * (n - 1)) / 2 / ((n * (n - 1)) / 2 + n * 3)) * 100));

/* ---------- billing ---------- */

export const hourlyRate = (inst: Pick<SimInstance, 'type' | 'region'>): number =>
  (instanceById(inst.type)?.hourlyPrice ?? 0) * (regionById(inst.region)?.priceMultiplier ?? 1);

/** Simulated spend so far, from simulated uptime. */
export const accruedCost = (inst: SimInstance): number => (hourlyRate(inst) * inst.uptimeTicks * TICK_MINUTES) / 60;
export const totalAccrued = (state: SimState): number => state.instances.reduce((s, i) => s + accruedCost(i), state.retiredCost);

/** Monthly estimate: 8 h/day × 21 working days, active instances only. */
export const monthlyEstimate = (list: SimInstance[]): number =>
  list.filter((i) => isActive(i.status)).reduce((s, i) => s + hourlyRate(i) * 8 * 21, 0);

export function overview(state: SimState) {
  const act_ = activeInstances(state);
  const by = (s: InstanceStatus) => act_.filter((i) => i.status === s).length;
  const avg = (k: keyof Metrics) => (act_.length ? Math.round(act_.reduce((s, i) => s + i.metrics[k], 0) / act_.length) : 0);
  return {
    total: act_.length,
    running: by('running'),
    sleeping: by('sleeping'),
    meeting: by('meeting'),
    avgProductivity: avg('productivity'),
    avgCaffeine: avg('caffeine'),
    monthly: monthlyEstimate(act_),
    incidents: act_.filter((i) => i.status === 'burned_out' || i.status === 'awaiting_coffee').length,
    morale: avg('mood'),
  };
}

/* ---------- demo ---------- */

export function loadDemo(state: SimState, now: number) {
  const r1 = provision(
    state,
    { name: 'prod-firefighter', type: 'h3.devops', region: 'eu-west-pub-1', motivation: 'mortgage', tags: ['prod'] },
    now,
  );
  const r2 = provision(
    state,
    { name: 'summer-intern', type: 'h1.nano', region: 'home-office-1', remote: true, motivation: 'passion' },
    now,
  );
  const r3 = provision(
    state,
    { name: 'vp-of-strategy', type: 'h5.executive', region: 'us-west-garage-1', motivation: 'financial' },
    now,
  );
  provision(
    state,
    { name: 'archive-keeper', type: 'h3.memory', region: 'eu-central-office-1', motivation: 'spite', meetings: false },
    now,
  );
  createCluster(
    state,
    {
      name: 'three-daves',
      region: 'eu-west-pub-1',
      family: 'general',
      desired: 3,
      autoscaling: true,
      min: 2,
      max: 6,
      threshold: 40,
    },
    now,
  );
  for (let i = 0; i < 3; i++) tick(state, now);
  if (r1.instance) act(state, r1.instance.id, 'assign', now);
  if (r2.instance) act(state, r2.instance.id, 'coffee', now);
  if (r3.instance) act(state, r3.instance.id, 'meeting', now);
}
