export interface Release {
  version: string;
  date: string;
  tag?: 'major' | 'delayed' | 'current';
  changes: { kind: 'added' | 'changed' | 'known' | 'removed'; text: string }[];
  note?: string;
}

export const releases: Release[] = [
  {
    version: 'Human v2.0',
    date: 'TBD',
    tag: 'delayed',
    note: 'Status: Delayed indefinitely. Breaking changes remain incompatible with existing biological infrastructure.',
    changes: [
      { kind: 'changed', text: 'Proposed: 8-hour sleep requirement reduced to 0. Rejected by every existing instance.' },
      { kind: 'changed', text: 'Proposed: native backup and restore. Blocked on philosophy.' },
    ],
  },
  {
    version: 'MeatProxy v0.0.1',
    date: '2026',
    tag: 'current',
    changes: [
      { kind: 'added', text: 'Humans exposed through a REST API.' },
      { kind: 'added', text: 'Simulated provisioning.' },
      { kind: 'added', text: 'Caffeine metrics.' },
      { kind: 'added', text: 'Human as a Service.' },
      { kind: 'added', text: 'Enterprise-grade unnecessary abstraction.' },
    ],
  },
  {
    version: 'Human v1.9.9',
    date: '~2004',
    changes: [
      { kind: 'added', text: 'Social media.' },
      { kind: 'changed', text: 'Significantly reduced attention span.' },
      { kind: 'added', text: 'Asynchronous outrage.' },
    ],
  },
  {
    version: 'Human v1.9',
    date: '~1991',
    changes: [
      { kind: 'added', text: 'Internet connectivity.' },
      { kind: 'added', text: 'Remote communication.' },
      { kind: 'changed', text: 'Increased distraction surface area.' },
    ],
  },
  {
    version: 'Human v1.8',
    date: '~1760',
    tag: 'major',
    changes: [
      { kind: 'added', text: 'Industrial automation.' },
      { kind: 'changed', text: 'Increased workload throughput.' },
      { kind: 'added', text: 'Management layers.' },
    ],
  },
  {
    version: 'Human v1.5',
    date: '~3500 BC',
    changes: [
      { kind: 'added', text: 'Written communication.' },
      { kind: 'added', text: 'Documentation support.' },
      { kind: 'known', text: 'Nobody reads documentation.' },
    ],
  },
  {
    version: 'Human v1.1',
    date: '~10,000 BC',
    changes: [
      { kind: 'added', text: 'Agriculture.' },
      { kind: 'added', text: 'Persistent food storage.' },
      { kind: 'changed', text: 'Increased infrastructure density.' },
    ],
  },
  {
    version: 'Human v1.0',
    date: '~300,000 BC',
    tag: 'major',
    changes: [
      { kind: 'added', text: 'Consciousness.' },
      { kind: 'added', text: 'Basic physical movement.' },
      { kind: 'known', text: 'Mortality.' },
    ],
  },
];
