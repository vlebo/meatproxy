import { z } from 'astro/zod';
import { instanceById } from '~/data/instances';
import { regionById } from '~/data/regions';
import { MOTIVATION_SOURCES } from '~/lib/simulation/engine';

/** Fictional instance ids look like meat_8f92a. Used to validate path params. */
export const HUMAN_ID = /^meat_[0-9a-f]{5}$/;

export const provisionSchema = z
  .object({
    instance_type: z.string().max(40),
    region: z.string().max(40).default('eu-west-pub-1'),
    name: z.string().trim().min(1).max(60).optional(),
    caffeine_enabled: z.boolean().default(true),
    meetings_enabled: z.boolean().default(true),
    remote_work: z.boolean().default(false),
    motivation_source: z.enum(MOTIVATION_SOURCES).default('undefined'),
  })
  .strict();

export type ProvisionBody = z.infer<typeof provisionSchema>;

const COMPLAINTS = [
  'This could have been an email.',
  'Is there parking?',
  'Who moved my stapler?',
  'I was told there would be snacks.',
  'Can we push this to next sprint?',
];
const AVAILABILITY = ['now', 'after_coffee', 'after_lunch', 'after_this_meeting', 'monday'];
const STATUSES = ['procrastinating', 'provisioning', 'awaiting_coffee', 'running'];

/** Small non-crypto hash so the same request body always yields the same fictional human. */
function hash(s: string): number {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
  return h >>> 0;
}

export type ProvisionCheck = { ok: true } | { ok: false; status: 403 | 404; message: string };

export function checkProvision(body: ProvisionBody): ProvisionCheck {
  if (!instanceById(body.instance_type))
    return { ok: false, status: 404, message: `Unknown instance type "${body.instance_type}".` };
  const region = regionById(body.region);
  if (!region) return { ok: false, status: 404, message: `Unknown region "${body.region}".` };
  if (region.status === 'planned')
    return { ok: false, status: 403, message: `${region.name} is planned. ${region.limitations.join(' ')}` };
  return { ok: true };
}

export function fictionalHuman(body: ProvisionBody, salt = Date.now()) {
  const h = hash(JSON.stringify(body) + salt);
  const pick = <T>(arr: readonly T[], shift: number): T => arr[(h >>> shift) % arr.length]!;
  return {
    id: `meat_${(h & 0xfffff).toString(16).padStart(5, '0')}`,
    name: body.name ?? null,
    instance_type: body.instance_type,
    region: body.region,
    status: pick(STATUSES, 3),
    availability: pick(AVAILABILITY, 7),
    estimated_ready_at: 'maybe_tomorrow',
    caffeine_level: body.caffeine_enabled ? (h >>> 11) % 60 : 0,
    motivation: body.motivation_source === 'undefined' ? null : body.motivation_source,
    meetings_enabled: body.meetings_enabled,
    remote_work: body.remote_work,
    complaints: [pick(COMPLAINTS, 13)],
    simulated: true,
    persisted: false,
  };
}

export const actionSchemas = {
  coffee: z
    .object({
      cups: z.number().int().min(1).max(10).default(1),
      type: z.enum(['espresso', 'filter', 'decaf', 'tea']).default('filter'),
    })
    .strict(),
  sleep: z.object({ hours: z.number().min(0.25).max(16).default(8) }).strict(),
  meeting: z
    .object({ topic: z.string().trim().max(120).default('Sync'), minutes: z.number().int().min(5).max(480).default(60) })
    .strict(),
};
