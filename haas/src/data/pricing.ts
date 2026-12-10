import type { AddonId, PlanId, PricingModelId } from '~/types';

export interface PricingModel {
  id: PricingModelId;
  name: string;
  multiplier: number;
  description: string;
}

export const pricingModels: PricingModel[] = [
  {
    id: 'on-demand',
    name: 'On-demand Meat',
    multiplier: 1.0,
    description: 'Pay only for the hours during which your human claims to be working.',
  },
  {
    id: 'reserved-1y',
    name: 'Reserved Meat (1 year)',
    multiplier: 0.75,
    description: 'Commit to one year of biological infrastructure. Humans may disagree with the commitment.',
  },
  {
    id: 'reserved-3y',
    name: 'Reserved Meat (3 years)',
    multiplier: 0.55,
    description: 'Three-year commitment. Includes a cake on the anniversary. The cake is a cost centre.',
  },
  {
    id: 'spot',
    name: 'Spot Meat',
    multiplier: 0.25,
    description: 'Up to 75% cheaper. Instances may disappear without notice when a better opportunity becomes available.',
  },
  {
    id: 'dedicated',
    name: 'Dedicated Bare Meat',
    multiplier: 1.5,
    description: 'A dedicated human with no other workloads, except email, Slack and meetings.',
  },
];

export type AddonUnit = 'per-instance-day' | 'per-instance-month';

export interface Addon {
  id: AddonId;
  name: string;
  price: number;
  unit: AddonUnit;
  description: string;
}

export const addons: Addon[] = [
  {
    id: 'caffeine',
    name: 'Managed Caffeine',
    price: 6,
    unit: 'per-instance-day',
    description: 'Automated caffeine delivery with regional failover to instant.',
  },
  {
    id: 'lunch',
    name: 'Managed Lunch',
    price: 15,
    unit: 'per-instance-day',
    description: 'Scheduled nutrition. Reduces 14:00 hunger-related throttling.',
  },
  {
    id: 'meetingProtection',
    name: 'Meeting Protection™',
    price: 499,
    unit: 'per-instance-month',
    description: 'Declines calendar invitations that could have been an email.',
  },
  {
    id: 'emotionalSupport',
    name: 'Emotional Support Add-on',
    price: 99,
    unit: 'per-instance-month',
    description: 'A colleague who asks "how are you?" and waits for the answer.',
  },
  {
    id: 'excuses',
    name: 'Enterprise Excuse Generation',
    price: 49,
    unit: 'per-instance-month',
    description: 'Context-aware, audit-ready explanations for missed deadlines.',
  },
];

export interface Plan {
  id: PlanId;
  name: string;
  monthlyFee: number;
  feeLabel: string;
  features: string[];
  cta: string;
}

export const plans: Plan[] = [
  {
    id: 'free-range',
    name: 'Free Range',
    monthlyFee: 0,
    feeLabel: '$0/month',
    features: ['Community-supported human', 'Unpredictable availability', 'Opinions included', 'No SLA'],
    cta: 'Start free',
  },
  {
    id: 'professional',
    name: 'Professional',
    monthlyFee: 499,
    feeLabel: '$499/month platform fee',
    features: [
      'Priority caffeine distribution',
      'Dedicated support queue',
      'Business-hours availability',
      '66.6% SLA',
      'Compute billed separately',
    ],
    cta: 'Go professional',
  },
  {
    id: 'enterprise',
    name: 'Enterprise',
    // shortcut: the calculator uses an indicative fee; real "custom pricing" would need a sales flow
    monthlyFee: 4999,
    feeLabel: 'Custom pricing',
    features: [
      'Dedicated meat clusters',
      'Regional redundancy',
      'Account manager',
      'Unlimited meetings',
      'Custom excuses',
      'Compute billed separately',
    ],
    cta: 'Talk to a human',
  },
];

export const pricingModelById = (id: string) => pricingModels.find((m) => m.id === id);
export const planById = (id: string) => plans.find((p) => p.id === id);
