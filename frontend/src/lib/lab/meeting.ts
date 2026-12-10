export type MeetingInput = { participants: number; minutes: number; hourly: number; perWeek: number; weeks: number };
export type MeetingResult = { perMeeting: number; perWeek: number; perYear: number; hoursPerYear: number; workingDays: number };

export const CURRENCIES = { EUR: '€', USD: '$', GBP: '£', CHF: 'CHF ', JPY: '¥', INR: '₹', SEK: 'kr ' } as const;

export function validate(i: MeetingInput): string | null {
  // An emptied field arrives as '' (v-model.number), and '' >= 0 is true.
  const nums = [i.participants, i.minutes, i.hourly, i.perWeek, i.weeks]; // the caller's state also holds `currency`
  if (nums.some((v) => typeof v !== 'number' || !Number.isFinite(v))) return 'Fill in every field.';
  if (!(i.participants >= 1 && i.participants <= 10000)) return 'Participants must be between 1 and 10,000.';
  if (!(i.minutes >= 1 && i.minutes <= 1440)) return 'Duration must be between 1 and 1,440 minutes.';
  if (!(i.hourly >= 0 && i.hourly <= 100000)) return 'Hourly cost must be between 0 and 100,000.';
  if (!(i.perWeek >= 0 && i.perWeek <= 100)) return 'Meetings per week must be between 0 and 100.';
  if (!(i.weeks >= 0 && i.weeks <= 52)) return 'Working weeks must be between 0 and 52.';
  return null;
}

export function calculate(i: MeetingInput): MeetingResult {
  const hours = i.minutes / 60;
  const perMeeting = i.participants * hours * i.hourly;
  const perWeek = perMeeting * i.perWeek;
  const perYear = perWeek * i.weeks;
  const hoursPerYear = i.participants * hours * i.perWeek * i.weeks;
  return { perMeeting, perWeek, perYear, hoursPerYear, workingDays: hoursPerYear / 8 };
}

export function commentary(r: MeetingResult): string {
  if (r.perYear === 0) return 'No recurring cost detected. Either this meeting never happens or you have found enlightenment.';
  if (r.perYear < 2000) return 'Modest damage. This meeting might even be useful. Rare, but documented.';
  if (r.perYear < 20000) return 'An email remains a financially attractive alternative.';
  if (r.perYear < 100000) return 'Management recommends scheduling a follow-up meeting to discuss these findings.';
  if (r.perYear < 500000) return 'Congratulations. You have deployed an enterprise-grade money incinerator.';
  return 'This meeting has achieved significant cost without measurable output. Consider a small country instead.';
}

export const money = (n: number, sym: string) => `${sym}${Math.round(n).toLocaleString('en-GB')}`;
