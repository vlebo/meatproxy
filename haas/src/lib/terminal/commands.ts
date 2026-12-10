import { instanceById, instances as catalog } from '~/data/instances';
import { regions } from '~/data/regions';
import { fortunes } from '~/data/site';
import {
  act,
  activeInstances,
  totalAccrued,
  clusterMembers,
  hourlyRate,
  monthlyEstimate,
  overview,
  provision,
  type SimState,
} from '~/lib/simulation/engine';
import { STATUS_LABEL } from '~/lib/simulation/machine';

export interface TermContext {
  state: SimState;
  now: number;
  random?: () => number;
}

export interface TermResult {
  lines: string[];
  clear?: boolean;
  /** true when the simulation state was modified and should be persisted */
  changed?: boolean;
}

export const VERSION = 'meatctl 0.0.1 (browser preview, fictional)';
const MAX_INPUT = 200;

const HELP = [
  'MeatCTL browser terminal. All commands operate on your local simulation.',
  '',
  '  help                          show this help',
  '  clear                         clear the screen',
  '  version                       print version',
  '  whoami                        print identity',
  '  status                        fleet overview',
  '  regions                       list regions',
  '  instances list                list instances',
  '  instances describe <id>       show instance details',
  '  instances provision <type> [--region <id>]',
  '  instances coffee <id>         refuel an instance',
  '  instances sleep <id>          start scheduled maintenance',
  '  instances wake <id>           end scheduled maintenance',
  '  instances decommission <id>   decommission an instance',
  '  clusters list                 list clusters',
  '  billing                       simulated spend',
  '  fortune                       corporate excuse',
  '  exit',
  '',
  "Commands may be prefixed with 'meatctl'. Other commands may exist.",
];

const pad = (s: string, n: number) => (s.length >= n ? s.slice(0, n - 1) + ' ' : s + ' '.repeat(n - s.length));
const usd = (n: number) => n.toLocaleString('en-US', { style: 'currency', currency: 'USD' });

export function tokenize(input: string): string[] {
  return input.slice(0, MAX_INPUT).trim().split(/\s+/).filter(Boolean);
}

function instancesCmd(args: string[], ctx: TermContext): TermResult {
  const [sub, id, ...rest] = args;
  const { state, now } = ctx;
  switch (sub) {
    case undefined:
    case 'list':
    case 'ls': {
      const list = activeInstances(state);
      if (!list.length) return { lines: ['No instances. Try: instances provision h2.standard'] };
      return {
        lines: [
          pad('ID', 12) + pad('TYPE', 15) + pad('STATUS', 18) + 'CAFFEINE',
          ...list.map(
            (i) => pad(i.id, 12) + pad(i.type, 15) + pad(STATUS_LABEL[i.status], 18) + `${Math.round(i.metrics.caffeine)}%`,
          ),
        ],
      };
    }
    case 'describe': {
      if (!id) return { lines: ['usage: instances describe <id>'] };
      const i = state.instances.find((x) => x.id === id);
      if (!i) return { lines: [`error: instance ${id} not found (404: human went for coffee)`] };
      const m = i.metrics;
      return {
        lines: [
          `ID:            ${i.id}`,
          `Name:          ${i.name}`,
          `Type:          ${i.type} (${instanceById(i.type)?.name ?? '?'})`,
          `Region:        ${i.region}`,
          `Status:        ${STATUS_LABEL[i.status]}`,
          `Motivation:    ${i.config.motivation}`,
          `Productivity:  ${Math.round(m.productivity)}%`,
          `Caffeine:      ${Math.round(m.caffeine)}%`,
          `Stress:        ${Math.round(m.stress)}%`,
          `Hunger:        ${Math.round(m.hunger)}%`,
          `Mood:          ${Math.round(m.mood)}%`,
          `Workload:      ${Math.round(i.workload)}%`,
          `Rate:          ${usd(hourlyRate(i))}/h`,
          `Tags:          ${i.tags.join(', ') || '-'}`,
        ],
      };
    }
    case 'provision':
    case 'create': {
      if (!id)
        return { lines: ['usage: instances provision <type> [--region <id>]', `types: ${catalog.map((t) => t.id).join(', ')}`] };
      const ri = rest.indexOf('--region');
      const region = ri >= 0 ? (rest[ri + 1] ?? '') : 'eu-west-pub-1';
      const r = provision(state, { type: id, region }, now);
      if (!r.ok) return { lines: [`error: ${r.message}`] };
      return {
        lines: [
          'Provisioning human...',
          `Human provisioned successfully: ${r.instance!.id}`,
          ...(rand(ctx) < 0.4 ? ['WARNING: Human has requested remote work.'] : []),
        ],
        changed: true,
      };
    }
    case 'coffee':
    case 'sleep':
    case 'wake':
    case 'decommission': {
      if (!id) return { lines: [`usage: instances ${sub} <id>`] };
      const r = act(state, id, sub, now);
      return { lines: [r.ok ? r.message : `error: ${r.message}`], changed: r.ok };
    }
    default:
      return { lines: [`error: unknown subcommand "${sub}". Try 'help'.`] };
  }
}

const rand = (ctx: TermContext) => (ctx.random ?? Math.random)();

export function run(input: string, ctx: TermContext): TermResult {
  let tokens = tokenize(input);
  if (tokens[0] === 'meatctl') tokens = tokens.slice(1);
  const [cmd, ...args] = tokens;
  const line = tokens.join(' ');
  const { state, now } = ctx;

  if (!cmd) return { lines: [] };

  // easter eggs first: they match on the whole line
  if (/^kubectl\b/.test(line)) return { lines: ['error: humanity is not a Kubernetes resource (yet).'] };
  if (line === 'terraform destroy' || /^terraform destroy\b/.test(line))
    return { lines: ['Error: HR policy prevents this operation.'] };
  if (/^terraform\b/.test(line)) return { lines: ['The MeatProxy Terraform provider is a fictional preview. Nothing to apply.'] };
  if (/^(vim|vi|nvim)\b/.test(line)) return { lines: ['You have entered a permanent maintenance window.'] };
  if (/^rm\s+-rf\b/.test(line)) return { lines: ['Permission denied. Humans cannot be deleted. Only decommissioned, politely.'] };
  if (/^sudo\b/.test(line)) return { lines: ['Permission denied. Please contact your manager.'] };

  switch (cmd) {
    case 'help':
    case '?':
      return { lines: HELP };
    case 'clear':
    case 'cls':
      return { lines: [], clear: true };
    case 'version':
    case '--version':
      return { lines: [VERSION] };
    case 'whoami':
      return { lines: ['meat-operator (role: control-plane, clearance: snacks)'] };
    case 'status': {
      const o = overview(state);
      return {
        lines: [
          `Instances:          ${o.total} (${o.running} running, ${o.sleeping} sleeping, ${o.meeting} in meetings)`,
          `Avg productivity:   ${o.avgProductivity}%`,
          `Avg caffeine:       ${o.avgCaffeine}%`,
          `Cluster morale:     ${o.morale}%`,
          `Active incidents:   ${o.incidents}`,
          `Est. monthly spend: ${usd(o.monthly)} (fictional)`,
        ],
      };
    }
    case 'regions':
      return {
        lines: [
          pad('REGION', 24) + pad('NAME', 28) + 'STATUS',
          ...regions.map((r) => pad(r.id, 24) + pad(r.name, 28) + r.status),
        ],
      };
    case 'instances':
    case 'instance':
    case 'humans':
      return instancesCmd(args, ctx);
    case 'clusters': {
      if (args[0] && args[0] !== 'list')
        return { lines: [`error: unknown subcommand "${args[0]}". Clusters are created in the console.`] };
      if (!state.clusters.length) return { lines: ['No clusters. Create one in the Clusters tab.'] };
      return {
        lines: [
          pad('ID', 16) + pad('NAME', 20) + pad('REGION', 22) + 'REPLICAS',
          ...state.clusters.map((c) => {
            return pad(c.id, 16) + pad(c.name, 20) + pad(c.region, 22) + `${clusterMembers(state, c.id).length}/${c.desired}`;
          }),
        ],
      };
    }
    case 'billing': {
      const accrued = totalAccrued(state);
      return {
        lines: [
          `Accrued (simulated): ${usd(accrued)}`,
          `Monthly estimate:    ${usd(monthlyEstimate(state.instances))}`,
          '',
          'No money has changed hands. Unlike most cloud providers, we consider this a feature.',
        ],
      };
    }
    case 'fortune':
      return { lines: [fortunes[Math.floor(rand(ctx) * fortunes.length)] ?? fortunes[0]!] };
    case 'coffee': {
      const targets = activeInstances(state).filter((i) => i.config.caffeine);
      if (!targets.length) return { lines: ['Caffeine supply replenished.'] }; // the easter egg: nothing to refuel
      const done = targets.filter((i) => act(state, i.id, 'coffee', now).ok).length; // asleep, at lunch etc. refuse
      if (!done) return { lines: ['No instance could take coffee right now (provisioning, asleep, at lunch or away).'] };
      return { lines: [`Caffeine supply replenished: ${done} of ${targets.length}.`], changed: true };
    }
    case 'exit':
    case 'quit':
    case 'logout':
      return { lines: ['There is no escape from enterprise infrastructure.'] };
    case 'ls':
      return { lines: ['coffee.txt  excuses/  motivation.bak  definitely-not-a-cv.pdf'] };
    case 'cat':
      return {
        lines:
          args[0] === 'coffee.txt'
            ? ['Out of coffee. See incident inc-2026-029.']
            : [`cat: ${args[0] ?? ''}: No such file or directory`],
      };
    case 'ping':
      return { lines: ['PING human: 64 bytes, time=3.2 hours (human was in a meeting)'] };
    default:
      return { lines: [`command not found: ${cmd}. Try 'help'.`] };
  }
}
