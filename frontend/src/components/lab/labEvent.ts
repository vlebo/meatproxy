import { call } from '../../lib/client';

const sent = new Set<string>();
/** For signed-in humans only: tells the backend a tool was used so it can award a badge. No inputs are sent. */
export function labEvent(tool: string, signedIn: boolean) {
  if (!signedIn || sent.has(tool)) return;
  sent.add(tool);
  call('POST', '/me/lab-events', { tool }).catch(() => sent.delete(tool));
}
