/**
 * Instance lifecycle state machine.
 *
 * TRANSITIONS[action][from] = to. If there is no entry, the action is invalid from that state.
 * Automatic transitions happen in the engine's `tick`; AUTO_TRANSITIONS lists them for reference only.
 */

export const STATUSES = [
  'provisioning',
  'running',
  'sleeping',
  'procrastinating',
  'meeting',
  'lunch',
  'leave',
  'burned_out',
  'awaiting_coffee',
  'resigned',
  'decommissioned',
] as const;

export type InstanceStatus = (typeof STATUSES)[number];

export const STATUS_LABEL: Record<InstanceStatus, string> = {
  provisioning: 'Provisioning',
  running: 'Running',
  sleeping: 'Sleeping',
  procrastinating: 'Procrastinating',
  meeting: 'In a meeting',
  lunch: 'On lunch',
  leave: 'On annual leave',
  burned_out: 'Burned out',
  awaiting_coffee: 'Awaiting coffee',
  resigned: 'Resigned',
  decommissioned: 'Decommissioned',
};

export const ACTIONS = [
  'coffee',
  'feed',
  'assign',
  'meeting',
  'cancelMeeting',
  'sleep',
  'wake',
  'reboot',
  'holiday',
  'recall',
  'decommission',
] as const;

export type InstanceAction = (typeof ACTIONS)[number];

export const ACTION_LABEL: Record<InstanceAction, string> = {
  coffee: 'Refuel with coffee',
  feed: 'Feed',
  assign: 'Assign workload',
  meeting: 'Schedule meeting',
  cancelMeeting: 'Cancel meeting',
  sleep: 'Put to sleep',
  wake: 'Wake',
  reboot: 'Reboot',
  holiday: 'Send on holiday',
  recall: 'Recall from holiday',
  decommission: 'Decommission',
};

type Table = Record<InstanceAction, Partial<Record<InstanceStatus, InstanceStatus>>>;

const WORKING = ['running', 'procrastinating', 'awaiting_coffee'] as const;
const each = (from: readonly InstanceStatus[], to: InstanceStatus | 'same') =>
  Object.fromEntries(from.map((s) => [s, to === 'same' ? s : to])) as Partial<Record<InstanceStatus, InstanceStatus>>;

export const TRANSITIONS: Table = {
  coffee: { ...each(WORKING, 'running'), meeting: 'meeting', burned_out: 'burned_out' },
  feed: { ...each(WORKING, 'lunch'), meeting: 'meeting', burned_out: 'burned_out' },
  assign: { running: 'running', procrastinating: 'running', awaiting_coffee: 'awaiting_coffee' },
  meeting: { ...each(WORKING, 'meeting'), lunch: 'meeting' },
  cancelMeeting: { meeting: 'running' },
  sleep: each([...WORKING, 'burned_out', 'meeting', 'lunch'], 'sleeping'),
  wake: { sleeping: 'running' },
  reboot: each([...WORKING, 'burned_out', 'sleeping', 'meeting', 'lunch'], 'provisioning'),
  holiday: each([...WORKING, 'burned_out', 'sleeping'], 'leave'),
  recall: { leave: 'running' },
  decommission: each(
    STATUSES.filter((s) => s !== 'decommissioned'),
    'decommissioned',
  ),
};

export const AUTO_TRANSITIONS: { from: InstanceStatus; to: InstanceStatus; when: string }[] = [
  { from: 'provisioning', to: 'running', when: 'provisioning timer elapses' },
  { from: 'meeting', to: 'running', when: 'meeting ends' },
  { from: 'lunch', to: 'running', when: 'lunch ends' },
  { from: 'leave', to: 'running', when: 'holiday ends' },
  { from: 'sleeping', to: 'running', when: 'energy fully restored' },
  { from: 'running', to: 'awaiting_coffee', when: 'caffeine < 10 and caffeine enabled' },
  { from: 'running', to: 'procrastinating', when: 'motivation < 30, random' },
  { from: 'procrastinating', to: 'running', when: 'motivation >= 30, random' },
  { from: 'running', to: 'burned_out', when: 'stress >= 95' },
  { from: 'burned_out', to: 'resigned', when: 'stress >= 90, random (fictional resignation event)' },
];

export const canTransition = (action: InstanceAction, from: InstanceStatus): boolean => TRANSITIONS[action][from] !== undefined;

export const nextStatus = (action: InstanceAction, from: InstanceStatus): InstanceStatus | undefined => TRANSITIONS[action][from];

export const isActive = (s: InstanceStatus) => s !== 'resigned' && s !== 'decommissioned';

export const availableActions = (from: InstanceStatus): InstanceAction[] => ACTIONS.filter((a) => canTransition(a, from));
