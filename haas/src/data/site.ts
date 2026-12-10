import { url } from '~/lib/url';
export const site = {
  name: import.meta.env.PUBLIC_SITE_NAME || 'MeatProxy',
  domain: 'meatproxy.space',
  github: (import.meta.env.PUBLIC_GITHUB_URL as string | undefined) || 'https://github.com/vlebo/meatproxy',
  tagline: 'Enterprise-grade organic intelligence. Pre-trained by society. Fine-tuned by trauma. Powered by coffee.',
};

export const announcements = [
  'Introducing MeatProxy v0.0.1: Humanity is now generally available.',
  'Human 2.0 delayed indefinitely due to backward compatibility concerns.',
  'No GPUs were harmed in the making of this platform.',
  'Scheduled maintenance: Every night, approximately eight hours.',
  'Now supporting humans with up to two monitors.',
];

export const slogans = [
  'Bare meat. No virtualization.',
  'Humans. Now available as an API.',
  'The future is human. Again.',
  'Infrastructure with feelings.',
  'Deploy humans, not models.',
  'Carbon-based computing at scale.',
  'Real intelligence. Questionable availability.',
  'No GPUs. Just dudes.',
  'Powered by carbohydrates.',
  'Your AI needs a human.',
  'Artificial intelligence. Natural stupidity.',
  'Make infrastructure biological again.',
  'Intelligence without the artificial ingredients.',
  'Naturally intelligent. Artificially motivated.',
  'Stop training models. Start hiring meat.',
  'Your workloads deserve someone who cares. Or pretends to.',
];

export const fortunes = [
  'The ticket was unclear.',
  'It works on my machine.',
  "It's probably DNS.",
  'We are blocked on another team.',
  'That was a known issue.',
  'The requirements changed.',
  'This is a temporary workaround.',
  'Legacy code. Not ours.',
  'We are prioritising stability this quarter.',
  'The intern deployed it.',
  'Mercury is in retrograde.',
  'This could have been an email.',
  'We will circle back after the offsite.',
  'The estimate assumed no meetings.',
  'Monday.',
];

export interface NavItem {
  label: string;
  href: string;
  children?: { label: string; href: string; desc?: string }[];
}

export const nav: NavItem[] = [
  {
    label: 'Products',
    href: url('/products/human-compute'),
    children: [
      { label: 'Human Compute', href: url('/products/human-compute'), desc: 'On-demand biological instances' },
      { label: 'Meat Clusters', href: url('/products/meat-clusters'), desc: 'Orchestrated groups of humans' },
      { label: 'Spot Humans', href: url('/products/spot-humans'), desc: 'Cheap. Fleeting. Opportunistic.' },
      { label: 'Bare Meat', href: url('/products/bare-meat'), desc: 'Dedicated, single-tenant humans' },
    ],
  },
  { label: 'Instances', href: url('/instances') },
  { label: 'Pricing', href: url('/pricing') },
  { label: 'MeatBench', href: url('/benchmarks') },
  { label: 'Docs', href: url('/docs/') },
  {
    label: 'Company',
    href: url('/about'),
    children: [
      { label: 'About', href: url('/about') },
      { label: 'Careers', href: url('/careers') },
      { label: 'Security', href: url('/security') },
      { label: 'Changelog', href: url('/changelog') },
    ],
  },
  { label: 'Status', href: url('/status') },
  { label: 'Console', href: url('/console') },
];

export const footer = [
  {
    title: 'Product',
    links: [
      { label: 'Human Compute', href: url('/products/human-compute') },
      { label: 'Bare Meat', href: url('/products/bare-meat') },
      { label: 'Spot Humans', href: url('/products/spot-humans') },
      { label: 'Meat Clusters', href: url('/products/meat-clusters') },
      { label: 'Pricing', href: url('/pricing') },
    ],
  },
  {
    title: 'Developers',
    links: [
      { label: 'Documentation', href: url('/docs/') },
      { label: 'API Reference', href: url('/docs/developer-tools/api-reference/') },
      { label: 'API Playground', href: url('/playground') },
      { label: 'CLI', href: url('/docs/developer-tools/meatctl/') },
      { label: 'Terraform', href: url('/docs/developer-tools/terraform/') },
      { label: 'Error Codes', href: url('/docs/operations/error-codes/') },
    ],
  },
  {
    title: 'Company',
    links: [
      { label: 'About', href: url('/about') },
      { label: 'Careers', href: url('/careers') },
      { label: 'Changelog', href: url('/changelog') },
      { label: 'Security', href: url('/security') },
      { label: 'Status', href: url('/status') },
    ],
  },
  {
    title: 'Legal',
    links: [
      { label: 'Terms of Servitude', href: url('/legal/terms') },
      { label: 'Privacy Policy', href: url('/legal/privacy') },
      { label: 'Cookie Policy', href: url('/legal/cookies') },
      { label: 'Acceptable Meat Policy', href: url('/legal/acceptable-use') },
      { label: 'SLA', href: url('/legal/sla') },
    ],
  },
];
