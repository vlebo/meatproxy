import type { Incident, ServiceStatus } from '~/types';
import { mulberry32 } from '~/lib/simulation/rng';

export const statusLabels: Record<ServiceStatus, string> = {
  operational: 'Operational',
  degraded: 'Degraded Performance',
  partial: 'Partial Outage',
  major: 'Major Outage',
  meeting: 'In a Meeting',
  investigating: 'Investigating',
  coffee: 'Awaiting Coffee',
  leave: 'On Annual Leave',
};

export interface StatusService {
  id: string;
  name: string;
  status: ServiceStatus;
  uptime90: number;
  note?: string;
}

export const services: StatusService[] = [
  { id: 'eu-cluster', name: 'European Meat Cluster', status: 'operational', uptime90: 71.2 },
  {
    id: 'na-cluster',
    name: 'North American Meat Cluster',
    status: 'degraded',
    uptime90: 66.9,
    note: 'Elevated email latency after 17:00.',
  },
  { id: 'apac-cluster', name: 'Asia Pacific Meat Cluster', status: 'operational', uptime90: 74.8 },
  {
    id: 'caffeine-cdn',
    name: 'Caffeine Distribution Network',
    status: 'coffee',
    uptime90: 88.1,
    note: 'Restocking eu-west-pub-1.',
  },
  { id: 'mgmt-api', name: 'Management API', status: 'meeting', uptime90: 52.3, note: 'Returns after the sync.' },
  { id: 'hr-engine', name: 'HR Policy Engine', status: 'operational', uptime90: 99.9 },
  { id: 'meetings', name: 'Meeting Scheduling Service', status: 'operational', uptime90: 100 },
  {
    id: 'friday',
    name: 'Friday Productivity',
    status: 'partial',
    uptime90: 41.0,
    note: 'Capacity loss expected after 14:00.',
  },
  {
    id: 'monday',
    name: 'Monday Initialization',
    status: 'investigating',
    uptime90: 38.6,
    note: 'See ongoing incident.',
  },
  { id: 'bio-auth', name: 'Biological Authentication', status: 'operational', uptime90: 97.4 },
  { id: 'lunch', name: 'Lunch Distribution', status: 'operational', uptime90: 95.0 },
  {
    id: 'emotional',
    name: 'Emotional Stability Service',
    status: 'leave',
    uptime90: 63.3,
    note: 'Back on the 14th.',
  },
];

export const incidents: Incident[] = [
  {
    id: 'inc-2026-031',
    title: 'Major outage: Monday',
    impact: 'critical',
    services: ['monday', 'eu-cluster', 'na-cluster'],
    updates: [
      { at: '2026-11-23T09:00:00Z', status: 'investigating', message: 'Engineers have identified Monday as the root cause.' },
      { at: '2026-11-23T09:15:00Z', status: 'identified', message: 'Caffeine mitigation has been initiated.' },
      { at: '2026-11-23T10:30:00Z', status: 'monitoring', message: 'Some biological instances have recovered.' },
      { at: '2026-11-23T12:00:00Z', status: 'monitoring', message: 'Incident response has entered a scheduled lunch window.' },
      { at: '2026-11-23T17:00:00Z', status: 'postponed', message: 'Engineers have decided to revisit the issue tomorrow.' },
    ],
  },
  {
    id: 'inc-2026-030',
    title: 'Global productivity degraded by mandatory all-hands meeting',
    impact: 'major',
    services: ['eu-cluster', 'na-cluster', 'apac-cluster', 'meetings'],
    updates: [
      {
        at: '2026-11-19T15:00:00Z',
        status: 'investigating',
        message: 'All instances have entered a synchronous blocking operation.',
      },
      {
        at: '2026-11-19T15:45:00Z',
        status: 'identified',
        message: 'The meeting has reached the Q&A section. Nobody has questions.',
      },
      {
        at: '2026-11-19T16:10:00Z',
        status: 'resolved',
        message: 'Meeting ended 10 minutes early. Capacity was not recovered for the rest of the day.',
      },
    ],
  },
  {
    id: 'inc-2026-029',
    title: 'Coffee supply exhausted in eu-west-pub-1',
    impact: 'major',
    services: ['caffeine-cdn', 'eu-cluster'],
    updates: [
      {
        at: '2026-11-14T08:12:00Z',
        status: 'investigating',
        message: 'Multiple instances report the coffee machine displaying "DESCALE".',
      },
      { at: '2026-11-14T08:40:00Z', status: 'identified', message: 'Nobody knows how to descale it.' },
      {
        at: '2026-11-14T09:30:00Z',
        status: 'monitoring',
        message: 'Traffic rerouted to the café across the street. Latency increased by one queue.',
      },
      {
        at: '2026-11-14T11:05:00Z',
        status: 'resolved',
        message: 'Machine descaled by the h3.memory instance, who had the manual.',
      },
    ],
  },
  {
    id: 'inc-2026-028',
    title: 'Executive instance entered an infinite presentation loop',
    impact: 'minor',
    services: ['mgmt-api'],
    updates: [
      {
        at: '2026-11-06T10:00:00Z',
        status: 'investigating',
        message: 'An h5.executive has returned to slide 1 for the fourth time.',
      },
      {
        at: '2026-11-06T11:20:00Z',
        status: 'resolved',
        message: 'Loop terminated when the meeting room was needed by another team.',
      },
    ],
  },
  {
    id: 'inc-2026-027',
    title: 'HR policy deployment caused widespread permission errors',
    impact: 'major',
    services: ['hr-engine', 'bio-auth'],
    updates: [
      {
        at: '2026-10-28T09:00:00Z',
        status: 'investigating',
        message: 'A new expense policy has rendered all instances unable to buy pens.',
      },
      {
        at: '2026-10-28T13:00:00Z',
        status: 'identified',
        message: 'Policy requires approval from a role that was removed in the last reorganisation.',
      },
      { at: '2026-10-29T10:00:00Z', status: 'resolved', message: 'Policy rolled back. Pens restored.' },
    ],
  },
  {
    id: 'inc-2026-026',
    title: 'Friday afternoon experienced an unexpected loss of compute capacity',
    impact: 'minor',
    services: ['friday'],
    updates: [
      {
        at: '2026-10-24T14:00:00Z',
        status: 'investigating',
        message: 'Instances report as "online" but are not responding to requests.',
      },
      { at: '2026-10-24T16:30:00Z', status: 'resolved', message: "Expected behaviour. Closed as Won't Fix." },
    ],
  },
  {
    id: 'inc-2026-025',
    title: 'Management API returned an invalid strategy',
    impact: 'major',
    services: ['mgmt-api'],
    updates: [
      {
        at: '2026-10-15T10:00:00Z',
        status: 'investigating',
        message: "The control plane returned a strategy that contradicts last quarter's strategy.",
      },
      { at: '2026-10-15T14:00:00Z', status: 'identified', message: 'Both strategies are marked as the top priority.' },
      {
        at: '2026-10-20T09:00:00Z',
        status: 'resolved',
        message: 'A third strategy was issued, superseding both. Data plane instances have been asked to remain agile.',
      },
    ],
  },
  {
    id: 'inc-2026-024',
    title: 'Unexpected holiday caused regional capacity shortage',
    impact: 'major',
    services: ['apac-cluster', 'eu-cluster'],
    updates: [
      {
        at: '2026-10-03T07:00:00Z',
        status: 'investigating',
        message: 'Zero instances reported for work in three availability zones.',
      },
      { at: '2026-10-03T07:30:00Z', status: 'identified', message: 'It is a public holiday. Nobody told the scheduler.' },
      {
        at: '2026-10-04T07:00:00Z',
        status: 'resolved',
        message: 'Capacity restored. Scheduler has been informed about calendars.',
      },
    ],
  },
  {
    id: 'inc-2026-023',
    title: 'Biological instance refused to work outside its job description',
    impact: 'minor',
    services: ['hr-engine'],
    updates: [
      {
        at: '2026-09-22T11:00:00Z',
        status: 'investigating',
        message: 'An h3.devops instance returned 403 to a request to "quickly fix the CSS".',
      },
      { at: '2026-09-22T11:05:00Z', status: 'resolved', message: 'Working as intended.' },
    ],
  },
];

export const scheduledMaintenance = [
  { window: 'Daily, 23:00–07:00 local', title: 'Nightly biological maintenance (sleep)', scope: 'All regions' },
  { window: 'Daily, 12:00–13:00 local', title: 'Lunch maintenance window', scope: 'All regions except us-west-garage-1' },
  { window: '24 Dec – 2 Jan', title: 'Regional outage: holidays', scope: 'Most regions' },
  { window: 'Every Friday after 14:00', title: 'Planned degradation', scope: 'Friday Productivity' },
];

export type DayState = 'ok' | 'degraded' | 'outage';

/** 90 days of history for one service, derived from its uptime. Stable across builds. */
export function serviceHistory(service: StatusService, days = 90): DayState[] {
  const rand = mulberry32([...service.id].reduce((h, c) => h * 31 + c.charCodeAt(0), 7));
  const bad = (100 - service.uptime90) / 100;
  return Array.from({ length: days }, () => {
    const r = rand();
    if (r < bad * 0.35) return 'outage';
    if (r < bad) return 'degraded';
    return 'ok';
  });
}
