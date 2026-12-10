export type InstanceFamily = 'general' | 'compute' | 'memory' | 'caffeine' | 'management' | 'legacy' | 'creative' | 'spot';

export type Availability = 'available' | 'limited' | 'waitlist';

export type RegionId =
  | 'eu-west-pub-1'
  | 'eu-central-office-1'
  | 'eu-south-beach-1'
  | 'us-east-cubicle-1'
  | 'us-west-garage-1'
  | 'ap-south-coffee-1'
  | 'ap-northeast-office-1'
  | 'home-office-1'
  | 'moon-1';

/** Fictional 0–100 ratings. Not measurements of anything. */
export type Rating = number;

export interface InstanceType {
  id: string;
  name: string;
  family: InstanceFamily;
  description: string;
  hourlyPrice: number;
  cores: number;
  memoryRating: Rating;
  contextRetention: string;
  productivity: Rating;
  caffeineCupsPerDay: number;
  meetingSusceptibility: Rating;
  hallucinationRate: Rating;
  mobility: string;
  typicalUptime: string;
  maintenance: string;
  peakProductivity: string;
  nativeInterfaces: string[];
  cooling: string;
  recommendedWorkloads: string[];
  unsupportedWorkloads: string[];
  regions: RegionId[];
  knownLimitations: string[];
  os: string;
  availability: Availability;
  featured?: boolean;
}

export interface Region {
  id: RegionId;
  name: string;
  location: string;
  status: 'available' | 'seasonal' | 'planned';
  zones: string[];
  priceMultiplier: number;
  operatingHours: string;
  coffee: string;
  latency: string;
  productivity: string;
  limitations: string[];
}

export type PricingModelId = 'on-demand' | 'reserved-1y' | 'reserved-3y' | 'spot' | 'dedicated';
export type PlanId = 'free-range' | 'professional' | 'enterprise';
export type AddonId = 'caffeine' | 'lunch' | 'meetingProtection' | 'emotionalSupport' | 'excuses';

export type ServiceStatus = 'operational' | 'degraded' | 'partial' | 'major' | 'meeting' | 'investigating' | 'coffee' | 'leave';

export interface IncidentUpdate {
  at: string; // ISO timestamp
  status: 'investigating' | 'identified' | 'monitoring' | 'resolved' | 'postponed';
  message: string;
}

export interface Incident {
  id: string;
  title: string;
  impact: 'minor' | 'major' | 'critical' | 'maintenance';
  services: string[];
  updates: IncidentUpdate[];
}
