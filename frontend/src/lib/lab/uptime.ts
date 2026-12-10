/** All inputs are hours per working day, except breaks in minutes. Overlaps are resolved explicitly. */
export type UptimeInput = {
  sleep: number;
  work: number;
  meetings: number;
  lunch: number;
  coffeeBreaks: number;
  coffeeMinutes: number;
  procrastination: number;
  daysPerWeek: number;
};

export function validate(i: UptimeInput): string | null {
  for (const v of Object.values(i))
    if (typeof v !== 'number' || !Number.isFinite(v) || v < 0) return 'Fill in every field with zero or more.';
  if (i.daysPerWeek > 7) return 'A week has seven days. We checked.';
  if (i.sleep + i.work + i.lunch > 24) return 'Sleep + work + lunch exceed 24 hours. Even humans cannot do that.';
  const coffee = (i.coffeeBreaks * i.coffeeMinutes) / 60;
  if (i.meetings + i.procrastination + coffee > i.work)
    return 'Meetings, procrastination and coffee happen during work hours, so together they cannot exceed working hours.';
  return null;
}

export function calculate(i: UptimeInput) {
  const coffee = (i.coffeeBreaks * i.coffeeMinutes) / 60;
  const awake = 24 - i.sleep;
  const focused = Math.max(0, i.work - i.meetings - i.procrastination - coffee);
  const weekHours = 24 * 7;
  return {
    theoreticalAvailability: (awake / 24) * 100,
    workAvailabilityWeek: ((i.work * i.daysPerWeek) / weekHours) * 100,
    focusedHoursDay: focused,
    focusedShareOfWork: i.work ? (focused / i.work) * 100 : 0,
    maintenanceWindow: window_(i.sleep),
  };
}

function window_(sleep: number) {
  // Assume maintenance ends at 07:00 (self-reported humans are rarely precise either).
  const m = (((7 * 60 - Math.round(sleep * 60)) % 1440) + 1440) % 1440; // round once, in minutes: never "23:60"
  return `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}–07:00`;
}

export function verdict(focusedShare: number): string {
  if (focusedShare >= 70) return 'Suspiciously productive. Diagnostics recommend a nap.';
  if (focusedShare >= 45) return 'Within normal human tolerances.';
  if (focusedShare >= 20) return 'Questionable. Mostly meetings and coffee, held together by optimism.';
  return 'Productive availability: theoretical. You are a meeting with a pulse.';
}
