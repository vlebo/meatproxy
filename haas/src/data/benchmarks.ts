export interface BenchCategory {
  id: string;
  name: string;
  group: 'physical' | 'cognitive' | 'workplace' | 'character';
}

export interface Competitor {
  id: string;
  name: string;
  kind: 'biological' | 'synthetic' | 'mineral' | 'tabular';
  profile: string;
  notes: string;
}

export const benchCategories: BenchCategory[] = [
  { id: 'jar', name: 'Opening a jar', group: 'physical' },
  { id: 'boilerplate', name: 'Writing boilerplate code', group: 'cognitive' },
  { id: 'busy', name: 'Pretending to be busy', group: 'workplace' },
  { id: 'passwords', name: 'Remembering passwords', group: 'cognitive' },
  { id: 'meetings', name: 'Surviving meetings', group: 'workplace' },
  { id: 'excuses', name: 'Making excuses', group: 'workplace' },
  { id: 'sarcasm', name: 'Understanding sarcasm', group: 'cognitive' },
  { id: 'monday', name: 'Working on Monday', group: 'workplace' },
  { id: 'grass', name: 'Touching grass', group: 'physical' },
  { id: 'coffee', name: 'Making coffee', group: 'physical' },
  { id: 'slack', name: 'Ignoring Slack', group: 'workplace' },
  { id: 'physical', name: 'Physical world interaction', group: 'physical' },
  { id: 'prod', name: 'Debugging production', group: 'cognitive' },
  { id: 'criticism', name: 'Accepting criticism', group: 'character' },
  { id: 'responsibility', name: 'Taking responsibility', group: 'character' },
];

export const competitors: Competitor[] = [
  {
    id: 'standard-human',
    name: 'Standard Human',
    kind: 'biological',
    profile: 'Reference h2.standard instance, tested after one coffee.',
    notes: 'Strong physical performance. Weak on Mondays. Remembered two passwords, both "Summer2024!".',
  },
  {
    id: 'caffeinated-human',
    name: 'Caffeinated Human',
    kind: 'biological',
    profile: 'h2.caffeine instance, tested after five coffees.',
    notes: 'Completed the benchmark in 40% of the allotted time, then completed it again to be sure.',
  },
  {
    id: 'senior-engineer',
    name: 'Senior Engineer',
    kind: 'biological',
    profile: 'h3.compute instance with 14 years of pre-training.',
    notes: 'Scored highly on production debugging. Asked why we were benchmarking at all.',
  },
  {
    id: 'executive',
    name: 'Enterprise Executive',
    kind: 'biological',
    profile: 'h5.executive instance, attended via an assistant.',
    notes: 'Delegated 11 of 15 categories. Results were presented with great confidence.',
  },
  {
    id: 'generic-llm',
    name: 'Generic LLM',
    kind: 'synthetic',
    profile: 'A large language model of unspecified origin and parameter count.',
    notes: 'Apologised for not being able to open the jar, then described opening a jar in detail.',
  },
  {
    id: 'rock',
    name: 'A Rock',
    kind: 'mineral',
    profile: 'Granite. Approximately 2 kg. Found outside the office.',
    notes: 'Did not react to criticism. Unmatched at ignoring Slack. Zero incidents caused.',
  },
  {
    id: 'spreadsheet',
    name: 'A Spreadsheet',
    kind: 'tabular',
    profile: 'Finance_Model_FINAL_v7.xlsx, 48 tabs.',
    notes: 'Runs a significant portion of the global economy. Has never touched grass.',
  },
  {
    id: 'three-daves',
    name: 'Three Guys Named Dave',
    kind: 'biological',
    profile: 'A meat cluster of three h2.standard instances, all named Dave.',
    notes: 'High redundancy. Communication overhead minimal: everyone answers to "Dave".',
  },
];

/** Fictional scores, 0–100. Ordered as benchCategories. */
const raw: Record<string, number[]> = {
  //                 jar boil busy pass meet exc sarc mon grass cof slack phys prod crit resp
  'standard-human': [92, 45, 99, 18, 64, 98, 91, 21, 100, 88, 55, 95, 50, 40, 35],
  'caffeinated-human': [95, 70, 60, 22, 40, 85, 80, 58, 70, 99, 10, 97, 72, 30, 45],
  'senior-engineer': [80, 88, 75, 35, 30, 90, 97, 40, 45, 85, 92, 78, 96, 55, 80],
  executive: [60, 5, 95, 12, 100, 100, 70, 65, 80, 15, 30, 70, 10, 15, 8],
  'generic-llm': [0, 98, 12, 85, 98, 76, 65, 100, 0, 0, 100, 0, 61, 99, 20],
  rock: [0, 0, 50, 0, 100, 0, 0, 100, 100, 0, 100, 1, 0, 100, 0],
  spreadsheet: [0, 30, 88, 100, 100, 40, 0, 100, 0, 0, 100, 0, 22, 100, 0],
  'three-daves': [99, 52, 97, 20, 70, 99, 93, 25, 100, 90, 60, 99, 58, 45, 33],
};

export const scores: Record<string, Record<string, number>> = Object.fromEntries(
  Object.entries(raw).map(([cid, vals]) => [cid, Object.fromEntries(benchCategories.map((c, i) => [c.id, vals[i] ?? 0]))]),
);

export const overall = (competitorId: string, categoryIds = benchCategories.map((c) => c.id)): number => {
  const s = scores[competitorId];
  if (!s || categoryIds.length === 0) return 0;
  return Math.round((categoryIds.reduce((sum, id) => sum + (s[id] ?? 0), 0) / categoryIds.length) * 10) / 10;
};
