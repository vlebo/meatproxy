/** Self-reported and fictional. "Meat proxy": a human who passes AI output along without reading it (Niklas Gruhn, 2026). */
export const QUESTIONS = [
  'I pasted an AI answer I had not read all the way through.',
  'Someone asked me something and I asked a chatbot before I thought about it.',
  "My manager's prompt reached the model through me, untouched.",
  'I approved code that a machine wrote and another machine reviewed.',
  'I replied to a summary of an email instead of the email.',
  'The process says "use AI" for this, so I did, whether it helped or not.',
  'I could not explain something I shipped this week.',
  'I said "great question" to a human, out of habit.',
] as const;
export const ANSWERS = ['Never', 'Sometimes', 'Daily'] as const;
// Questions 2 and 5 (0-based) are imposed by the job, the rest are habit: the diagnosis says which one it is.
const JOB = new Set([2, 5]);

const LEVELS = [
  'Unproxied. Suspiciously artisanal.',
  'Occasional relay.',
  'Part-time proxy.',
  'Full-time proxy, benefits pending.',
  'Load-bearing proxy.',
  'Fully proxied. The loop has your badge photo.',
] as const;

/** answers: one 0 (never), 1 (sometimes) or 2 (daily) per question. */
export function diagnose(answers: number[]) {
  const a = answers.map((n) => Math.min(2, Math.max(0, Math.round(n || 0))));
  const score = a.reduce((s, n) => s + n, 0);
  const max = QUESTIONS.length * 2;
  const level = score === 0 ? 0 : Math.min(5, 1 + Math.floor(((score - 1) / max) * 5));
  const job = a.reduce((s, n, i) => s + (JOB.has(i) ? n : 0), 0);
  const cause =
    score === 0
      ? 'No proxying detected. Either you are lucky or you did not read the questions.'
      : job * 2 >= score
        ? 'Root cause: the job. The loop was installed by someone above you. Not your fault.'
        : 'Root cause: the era. Everyone around you is doing it and the button is right there.';
  const symptoms = QUESTIONS.filter((_, i) => a[i] === 2).slice(0, 3);
  const prescription =
    level >= 4
      ? 'Write one thing today with no text box helping you. Post it in #confessions.'
      : level >= 2
        ? 'Read the next answer before you forward it. All of it. Then grumble here.'
        : 'Keep doing whatever you are doing. Tell the rest of us how.';
  return { score, max, level, title: LEVELS[level]!, cause, symptoms, prescription };
}
