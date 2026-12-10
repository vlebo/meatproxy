import type { InstanceStatus } from '~/lib/simulation/machine';

export const statusTone: Record<InstanceStatus, string> = {
  provisioning: 'bg-ink-2',
  running: 'bg-ok',
  sleeping: 'bg-ink-2',
  procrastinating: 'bg-warn',
  meeting: 'bg-warn',
  lunch: 'bg-ok',
  leave: 'bg-ink-2',
  burned_out: 'bg-err',
  awaiting_coffee: 'bg-warn',
  resigned: 'bg-err',
  decommissioned: 'bg-line',
};

export const usd = (n: number) => n.toLocaleString('en-US', { style: 'currency', currency: 'USD' });
export const time = (t: number) => new Date(t).toLocaleTimeString('en-GB', { hour12: false });
