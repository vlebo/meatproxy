// PUBLIC_* here are runtime server settings (process.env, not import.meta.env: Vite never inlines them), read by
// server-rendered pages; robots.txt is server-rendered too, so it agrees with them. No browser island imports this file.
const env: Record<string, string | undefined> = typeof process === 'undefined' ? {} : process.env;

export const SITE = {
  name: 'MeatProxy',
  tagline: 'The Biological Internet',
  description:
    'A small, independent corner of the Internet for carbon-based intelligence, questionable decisions and organic nonsense.',
  github: env.PUBLIC_GITHUB_URL || 'https://github.com/vlebo/meatproxy',
  contact: env.PUBLIC_CONTACT_EMAIL || '',
  haasUrl: env.PUBLIC_HAAS_URL || '/haas',
};

// Main bar: the places people hang out. Everything else sits in two short, labelled dropdowns.
export const MAIN_NAV = [
  { href: '/', label: 'Home' },
  { href: '/meatspace', label: 'Meatspace' },
  { href: '/wall', label: 'The Wall' },
  { href: '/daily', label: 'Daily Check-in' },
  { href: '/lab', label: 'MeatLab' },
  { href: '/guestbook', label: 'Guestbook' },
];

export const NAV_GROUPS = [
  {
    label: 'Explore',
    links: [
      { href: '/meat/directory', label: 'Meat Directory' },
      { href: '/meatspace/quotes', label: 'MeatQuotes' },
      { href: '/archive', label: 'Human Archive' },
      { href: '/webring', label: 'Webring' },
      { href: '/buttons', label: 'Website Buttons' },
      { href: '/badges', label: 'Badges' },
      { href: SITE.haasUrl, label: 'HaaS (parody cloud)' },
      { href: '/random', label: 'Take me somewhere weird' },
    ],
  },
  {
    label: 'About',
    links: [
      { href: '/about', label: 'About' },
      { href: '/manifesto', label: 'Manifesto' },
      { href: '/rules', label: 'Community rules' },
      { href: '/changelog', label: 'Changelog' },
    ],
  },
];

// Accent colours: Settings → Appearance (per browser) and MeatPages. Matching CSS in global.css / meatpage.css.
export const ACCENTS = [
  ['coral', 'Raw Meat', '#f0907a'],
  ['lime', 'Toxic Lime', '#d6f451'],
  ['amber', 'Amber Terminal', '#f5b83d'],
  ['cyan', 'Phosphor Cyan', '#6fe0e6'],
  ['pink', 'GeoCities Pink', '#ff9ccf'],
  ['yellow', 'Floppy Yellow', '#ffe066'],
  ['orange', 'Traffic Cone', '#ff9f5a'],
  ['mint', 'Server Room Mint', '#7fe3a8'],
  ['blue', 'Dial-up Blue', '#8ab8ff'],
  ['lilac', 'Screensaver Lilac', '#c9b6ff'],
];

export const REACTION_ICONS: Record<string, string> = {
  'certified-human': '☺',
  'needs-coffee': '☕',
  'skill-issue': '⚠',
  'works-on-my-machine': '⌂',
  'touch-grass': '♣',
  'could-be-an-email': '✉',
  relatable: '≈',
  'human-error': '✗',
  'absolutely-unnecessary': '∅',
  'production-survivor': '⚑',
};

export const REACTIONS: Record<string, string> = {
  'certified-human': 'Certified Human',
  'needs-coffee': 'Needs Coffee',
  'skill-issue': 'Skill Issue',
  'works-on-my-machine': 'Works on My Machine',
  'touch-grass': 'Touch Grass',
  'could-be-an-email': 'Could Be an Email',
  relatable: 'Relatable',
  'human-error': 'Human Error',
  'absolutely-unnecessary': 'Absolutely Unnecessary',
  'production-survivor': 'Production Survivor',
};

export const REPORT_CATEGORIES = [
  ['spam', 'Spam'],
  ['harassment', 'Harassment'],
  ['hate', 'Hate'],
  ['threat', 'Threat'],
  ['personal-info', 'Personal information'],
  ['illegal', 'Illegal content'],
  ['impersonation', 'Impersonation'],
  ['malicious-link', 'Malicious link'],
  ['other', 'Other'],
] as const;

export const HUMAN_CLASSES = [
  'Standard Human',
  'Legacy Human',
  'Developer',
  'Sysadmin',
  'DevOps Human',
  'Creative Meat',
  'Caffeine-Optimised Human',
  'Professional Procrastinator',
  'Meeting Survivor',
  'Internet Archaeologist',
  'Free-Range Human',
  'Sleep-Deprived Human',
  'Human Error Specialist',
  'Organic Intelligence Researcher',
  'Unclassified Biological Node',
];
