import { z } from 'astro/zod';
import { STATUSES } from '~/lib/simulation/machine';
import { createState, LIMITS, MOTIVATION_SOURCES, trimState, type SimState } from '~/lib/simulation/engine';

export const STORAGE_KEY = 'meatproxy.console';
/** Where an unreadable stored state is copied before the console replaces it. */
export const BACKUP_KEY = `${STORAGE_KEY}.bak`;
export const CURRENT_VERSION = 2;

const pct = z.number().min(0).max(100); // zod 4 numbers are finite by default
const str = (max: number) => z.string().max(max);

const metrics = z.object({
  brain: pct,
  memory: pct,
  caffeine: pct,
  motivation: pct,
  productivity: pct,
  stress: pct,
  hunger: pct,
  meetingLoad: pct,
  energy: pct,
  mood: pct,
});

const instance = z.object({
  id: str(40),
  name: str(60),
  type: str(40),
  region: str(40),
  status: z.enum(STATUSES),
  metrics,
  workload: pct,
  timer: z.number().int().min(0).max(1000),
  meetingsToday: z.number().int().min(0).max(1000),
  uptimeTicks: z.number().int().min(0),
  createdAt: z.number().int().min(0),
  tags: z.array(str(24)).max(8),
  config: z.object({
    caffeine: z.boolean(),
    remote: z.boolean(),
    meetings: z.boolean(),
    motivation: z.enum(MOTIVATION_SOURCES),
  }),
  clusterId: str(40).optional(),
});

const cluster = z.object({
  id: str(40),
  name: str(60),
  region: str(40),
  family: z.enum(['general', 'compute', 'memory', 'caffeine', 'management', 'legacy', 'creative', 'spot']),
  desired: z.number().int().min(0).max(10),
  autoscaling: z.boolean(),
  min: z.number().int().min(0).max(10),
  max: z.number().int().min(0).max(10),
  threshold: z.number().int().min(0).max(100),
  cooldown: z.number().int().min(0).max(100),
  createdAt: z.number().int().min(0),
});

const logEntry = z.object({
  id: z.number().int(),
  t: z.number().int().min(0),
  level: z.enum(['INFO', 'WARN', 'ERROR']),
  instanceId: str(40),
  type: z.enum(['lifecycle', 'caffeine', 'meeting', 'workload', 'hr', 'cluster', 'nutrition']),
  msg: str(300),
});

export const prefsSchema = z.object({
  tickMs: z.number().int().min(500).max(60000),
  paused: z.boolean(),
});
export type Prefs = z.infer<typeof prefsSchema>;
export const defaultPrefs: Prefs = { tickMs: 3000, paused: false };

export const storedV2 = z.object({
  version: z.literal(2),
  sim: z.object({
    instances: z.array(instance).max(LIMITS.instances * 2),
    clusters: z.array(cluster).max(LIMITS.clusters),
    logs: z.array(logEntry).max(LIMITS.logs * 2),
    rng: z.number().int().min(0),
    tick: z.number().int().min(0),
    logSeq: z.number().int().min(0),
    retiredCost: z.number().min(0).default(0), // added later: older saves have none
  }),
  prefs: prefsSchema,
});

/** v1 (pre-clusters): instances + logs only, no RNG state. Kept to exercise the migration path. */
export const storedV1 = z.object({
  version: z.literal(1),
  instances: z.array(instance),
  logs: z.array(logEntry),
  paused: z.boolean().optional(),
});

export type Stored = z.infer<typeof storedV2>;

export function migrate(data: unknown): Stored {
  const v = (data as { version?: unknown } | null)?.version;
  if (v === 1) {
    const old = storedV1.parse(data);
    return storedV2.parse({
      version: 2,
      sim: {
        instances: old.instances,
        clusters: [],
        logs: old.logs,
        rng: 42,
        tick: 0,
        logSeq: old.logs.reduce((m, l) => Math.max(m, l.id), 0),
      },
      prefs: { ...defaultPrefs, paused: old.paused ?? false },
    });
  }
  return storedV2.parse(data);
}

/** Enforces service limits on whatever was loaded: dead instances go first, then the oldest entries. */
function cap(s: Stored): Stored {
  // Ids address instances and key the UI lists: keep the first of any duplicate (a hand-edited file, or a save made
  // before logSeq was checked) instead of refusing the whole state.
  const seen = new Set<string>();
  s.sim.instances = s.sim.instances.filter((i) => !seen.has(i.id) && !!seen.add(i.id));
  const seenLog = new Set<number>();
  s.sim.logs = s.sim.logs.filter((l) => !seenLog.has(l.id) && !!seenLog.add(l.id));
  trimState(s.sim);
  s.sim.logs = s.sim.logs.slice(-LIMITS.logs);
  // A hand-edited file may carry a low logSeq: new entries must not reuse an existing id.
  s.sim.logSeq = s.sim.logs.reduce((m, l) => Math.max(m, l.id), s.sim.logSeq);
  return s;
}

export type LoadResult = { ok: true; data: Stored } | { ok: false; error: string; data: Stored };

export const freshStored = (seed = Date.now() % 100000): Stored => ({
  version: 2,
  sim: createState(seed),
  prefs: { ...defaultPrefs },
});

/** Never throws: corrupted or invalid data falls back to a fresh state with an error message. */
export function load(raw: string | null): LoadResult {
  if (!raw) return { ok: true, data: freshStored() };
  try {
    return { ok: true, data: cap(migrate(JSON.parse(raw))) };
  } catch (e) {
    const msg =
      e instanceof z.ZodError
        ? e.issues[0]
          ? `${e.issues[0].path.join('.')}: ${e.issues[0].message}`
          : 'invalid data'
        : 'not valid JSON';
    return { ok: false, error: `Stored state was unreadable (${msg}). Started fresh.`, data: freshStored() };
  }
}

export function importJson(text: string): { ok: true; data: Stored } | { ok: false; error: string } {
  if (!text.trim()) return { ok: false, error: 'File is empty.' };
  if (text.length > 2_000_000) return { ok: false, error: 'File too large (max 2 MB).' };
  const r = load(text);
  return r.ok ? r : { ok: false, error: r.error.replace(' Started fresh.', '') };
}

export const serialize = (sim: SimState, prefs: Prefs): string =>
  JSON.stringify({ version: CURRENT_VERSION, sim, prefs } satisfies Stored);
