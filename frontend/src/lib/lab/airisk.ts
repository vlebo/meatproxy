/** Fictional entertainment. Does not predict employment outcomes. */
export type AiInput = {
  job: string;
  meetings: number;
  coffee: number;
  spreadsheets: number;
  physical: number;
  dns: number;
  itDepends: number;
  responsibility: number;
  jars: number;
};
// Each 0..10 slider. Things machines are bad at reduce the fictional score.
export function assess(i: AiInput) {
  const clamp = (n: number) => Math.min(10, Math.max(0, n));
  let risk =
    50 +
    clamp(i.spreadsheets) * 3 +
    clamp(i.meetings) * 1.5 -
    clamp(i.physical) * 3 -
    clamp(i.dns) * 2 -
    clamp(i.responsibility) * 2.5 -
    clamp(i.jars) * 1.5 -
    clamp(i.itDepends) * 1 +
    (i.job === 'Middle management' ? 8 : 0);
  risk = Math.round(Math.min(97, Math.max(3, risk)));
  const defences: string[] = [];
  if (i.physical >= 5) defences.push('Can operate physical doors.');
  if (i.jars >= 5) defences.push('Can open jars without an API.');
  if (i.dns >= 5) defences.push('Can explain DNS, which no machine has ever done convincingly.');
  if (i.responsibility >= 5) defences.push('Takes responsibility, a feature not found in any model card.');
  if (i.itDepends >= 5) defences.push('Says "it depends", which is usually correct.');
  if (i.meetings >= 7) defences.push('Survives meetings that would crash a datacenter.');
  if (i.coffee >= 5) defences.push('Runs on coffee, which is cheaper than GPUs.');
  defences.push('Understands passive aggression.', 'Has undocumented institutional knowledge.');
  const rec =
    risk > 70 ? 'Learn to open jars. Immediately.' : risk > 40 ? 'Remain biological. Consider a hobby.' : 'Remain biological.';
  return { risk, defences: defences.slice(0, 5), recommendation: rec };
}
