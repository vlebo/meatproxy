import { url } from '~/lib/url';
export interface Product {
  slug: string;
  name: string;
  eyebrow: string;
  heading: string;
  lede: string;
  points: [string, string][];
  specs: [string, string][];
  instanceIds: string[];
  docs: string;
}

export const products: Product[] = [
  {
    slug: 'human-compute',
    name: 'Human Compute',
    eyebrow: 'PRODUCTS // HUMAN COMPUTE',
    heading: 'On-demand biological instances.',
    lede: 'Provision a pre-trained human in seconds. Pay by the hour. Receive results eventually.',
    points: [
      [
        'Twelve instance types',
        'From the h1.nano Intern to the h5.consultant. Each with one core and a different relationship with deadlines.',
      ],
      ['Per-hour billing', 'Billed for the hours the instance claims to be working, rounded in the instance’s favour.'],
      ['Native peripherals', 'Two hands, two eyes, one mouth with configurable verbosity. No drivers required.'],
      ['Lifecycle automation', 'Sleep, lunch and annual leave are managed by the platform. You cannot disable them. We tried.'],
    ],
    specs: [
      ['Cores per instance', '1 (biological)'],
      ['Boot time', '7–25 years (pre-training included)'],
      ['Warm start', '1 coffee'],
      ['Max instances per project', '100'],
      ['API', 'REST, meatctl (browser), Terraform (fictional preview)'],
    ],
    instanceIds: ['h2.standard', 'h3.compute', 'h3.devops'],
    docs: url('/docs/human-compute/provisioning/'),
  },
  {
    slug: 'meat-clusters',
    name: 'Meat Clusters',
    eyebrow: 'PRODUCTS // MEAT CLUSTERS',
    heading: 'Orchestrated groups of humans.',
    lede: 'Group instances into clusters with desired replicas, autoscaling and an ever-growing number of communication paths.',
    points: [
      ['Declarative replicas', 'Declare how many humans you want. The control plane will schedule a meeting to discuss it.'],
      ['Autoscaling', 'Scales out when average productivity drops below your threshold, which makes it drop further.'],
      [
        'Management overhead metrics',
        'Visualise the n(n−1)/2 communication paths that turn every new hire into three new Slack channels.',
      ],
      ['Self-healing', 'Resigned instances are replaced automatically. The farewell card is not.'],
    ],
    specs: [
      ['Max clusters per project', '20'],
      ['Replicas per cluster', '0–10'],
      ['Autoscaling cooldown', '6 ticks (30 simulated minutes)'],
      ['Health states', 'Healthy, Degraded, Underperforming, Down'],
      ['Known law', 'Brooks’s'],
    ],
    instanceIds: ['h2.standard', 'h2.caffeine', 'h1.micro'],
    docs: url('/docs/clusters/meat-clusters/'),
  },
  {
    slug: 'spot-humans',
    name: 'Spot Humans',
    eyebrow: 'PRODUCTS // SPOT HUMANS',
    heading: 'Cheap. Fleeting. Opportunistic.',
    lede: 'Spare biological capacity at a 75% discount. Instances may leave without notice when a better opportunity becomes available.',
    points: [
      ['×0.25 pricing', 'The same human, a quarter of the price, and a LinkedIn profile that is always “open to work”.'],
      ['Interruption notice', 'Two weeks, where local regulations require it. Otherwise a short message on a Friday.'],
      ['Fault-tolerant workloads', 'Ideal for batch jobs, research spikes and anything that can be finished by the next person.'],
      ['Seasonal capacity', 'h1.nano interns are abundant in summer and extinct by September.'],
    ],
    specs: [
      ['Pricing multiplier', '×0.25'],
      ['Interruption rate', 'Correlates with the job market'],
      ['Recommended for', 'Stateless, idempotent, low-commitment work'],
      ['Not recommended for', 'Anything with a handover'],
    ],
    instanceIds: ['h1.nano', 'h1.micro', 'h2.creative'],
    docs: url('/docs/human-compute/spot-humans/'),
  },
  {
    slug: 'bare-meat',
    name: 'Bare Meat',
    eyebrow: 'PRODUCTS // BARE MEAT',
    heading: 'Dedicated, single-tenant humans.',
    lede: 'A dedicated human with no other workloads, except email, Slack and meetings. No virtualization. No noisy neighbours, unless they are in the next cubicle.',
    points: [
      ['Single tenancy', 'Your human works for you and only you, contractually if not emotionally.'],
      ['No hypervisor', 'Direct access to the biological hardware. Please knock first.'],
      ['Predictable performance', 'Within the variance of one human life, which is to say: not very.'],
      ['Compliance friendly', 'Satisfies requirements that a specific person must be blamed.'],
    ],
    specs: [
      ['Pricing multiplier', '×1.5 (Dedicated Bare Meat)'],
      ['Tenancy', 'Single'],
      ['Hypervisor', 'None. Management is technically a hypervisor.'],
      ['Minimum commitment', 'One onboarding'],
    ],
    instanceIds: ['h3.compute', 'h4.legacy', 'h3.memory'],
    docs: url('/docs/human-compute/bare-meat/'),
  },
];
