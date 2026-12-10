export interface Vacancy {
  id: string;
  title: string;
  region: string;
  compensation: string;
  responsibilities: string[];
  requirements: string[];
  limitations: string[];
}

export const benefits = [
  'Oxygen included',
  'Occasional sunlight',
  'Unlimited access to meetings',
  'Competitive existential anxiety',
  'Scheduled maintenance windows',
  'Free water',
  'Opportunity to become legacy infrastructure',
  'Performance reviews performed by other humans',
];

export const vacancies: Vacancy[] = [
  {
    id: 'senior-bio-compute',
    title: 'Senior Biological Compute Instance',
    region: 'home-office-1',
    compensation: '1,200 MeatCredits/month + snacks',
    responsibilities: [
      'Execute workloads with minimal supervision',
      'Maintain a professional uptime',
      'Respond to pings within one coffee',
    ],
    requirements: ['One functioning biological core', '5+ years of being an adult', 'Familiarity with doors'],
    limitations: ['Cannot be horizontally scaled'],
  },
  {
    id: 'caffeine-sre',
    title: 'Staff Caffeine Reliability Engineer',
    region: 'eu-central-office-1',
    compensation: 'Fictional, but generous',
    responsibilities: [
      'Own the caffeine SLO (99.9% machine availability)',
      'Lead descaling incident response',
      'Capacity-plan milk',
    ],
    requirements: ['Can operate a portafilter under pressure', 'Experience with multi-region bean sourcing'],
    limitations: ['Will be blamed for every outage'],
  },
  {
    id: 'meeting-architect',
    title: 'Principal Meeting Architect',
    region: 'us-east-cubicle-1',
    compensation: '4 meetings/day, negotiable upwards',
    responsibilities: [
      'Design meetings about meetings',
      'Maintain the recurring-invite registry',
      'Deprecate standups that are not standing',
    ],
    requirements: ['10+ years of saying "let\'s take this offline"', 'Expert calendar tetris'],
    limitations: ['Has not written code since 2014'],
  },
  {
    id: 'human-infra',
    title: 'Human Infrastructure Engineer',
    region: 'eu-west-pub-1',
    compensation: 'Rounds paid by the company',
    responsibilities: [
      'Provision and decommission (fictional) humans',
      'Maintain the HR policy engine',
      'Write runbooks for lunch',
    ],
    requirements: ['Terraform', 'Empathy', 'Ability to say "it\'s DNS" convincingly'],
    limitations: ['On-call includes the pub quiz'],
  },
  {
    id: 'artificial-motivation',
    title: 'Director of Artificial Motivation',
    region: 'us-west-garage-1',
    compensation: 'Equity in a garage',
    responsibilities: [
      'Write all-hands slides',
      'Maintain the inspirational poster fleet',
      'Reframe challenges as opportunities',
    ],
    requirements: ['Unlimited optimism', 'Fluency in "synergy"'],
    limitations: ['Motivation is not transferable between instances'],
  },
  {
    id: 'vp-synergy',
    title: 'VP of Synergy',
    region: 'ap-northeast-office-1',
    compensation: 'A corner office in an open-plan floor',
    responsibilities: ['Align stakeholders', 'Leverage paradigms', 'Circle back'],
    requirements: ['Has said "move the needle" in a board meeting', 'A vest'],
    limitations: ['Output is difficult to measure'],
  },
  {
    id: 'cmo',
    title: 'Chief Meat Officer',
    region: 'home-office-1',
    compensation: 'Board-approved snacks',
    responsibilities: ['Own the meat roadmap', 'Represent the data plane to the control plane', 'Approve coffee budgets'],
    requirements: ['Leadership experience', 'Has touched grass at least once this year'],
    limitations: ['Single point of failure'],
  },
  {
    id: 'senior-legacy',
    title: 'Senior Legacy Human',
    region: 'us-east-cubicle-1',
    compensation: 'Whatever you ask. Seriously.',
    responsibilities: ['Keep the mainframe alive', 'Explain the 1987 batch job', 'Never retire'],
    requirements: ['COBOL', 'JCL', 'Patience'],
    limitations: ['Irreplaceable, and knows it'],
  },
  {
    id: 'existential-crisis',
    title: 'Junior Existential Crisis Engineer',
    region: 'eu-south-beach-1',
    compensation: 'Sunshine (seasonal)',
    responsibilities: ['Ask "but why?" at the right moments', 'Question requirements', 'Stare at the sea, productively'],
    requirements: ['Philosophy degree or equivalent life experience'],
    limitations: ['May quit to open a café'],
  },
  {
    id: 'site-reliability-human',
    title: 'Site Reliability Human',
    region: 'home-office-1',
    compensation: 'Pager included',
    responsibilities: ['Keep fictional humans available', 'Write blameless postmortems', 'Sleep when possible'],
    requirements: ['On-call experience', 'Ability to wake up and be coherent within 90 seconds'],
    limitations: ['Sleep is best-effort'],
  },
];

export const questionnaire = {
  families: [
    'General Purpose',
    'Compute Optimized',
    'Memory Optimized',
    'Caffeine Optimized',
    'Management Optimized',
    'Creative Workloads',
  ],
  caffeine: ['None', 'Moderate', 'High', 'Critical'],
  hours: ['Early (06–14)', 'Standard (09–17)', 'Late (12–20)', 'Nocturnal (22–06)'],
  meetings: ['None', 'Low', 'Medium', 'Unlimited'],
  motivation: ['Financial', 'Fear', 'Passion', 'Coffee', 'Mortgage', 'Spite', 'Undefined'],
  excuses: ['It works on my machine', "It's DNS", 'The ticket was unclear', "I'm blocked", 'Mercury is in retrograde'],
};
