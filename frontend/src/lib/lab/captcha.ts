export const QUESTIONS = [
  'Have you ever entered a room and forgotten why?',
  'Have you ever restarted something without knowing why it fixed the problem?',
  'Have you ever opened the refrigerator without knowing what you wanted?',
  'Have you ever said "you too" when it made no sense?',
  'Have you ever searched for your phone while holding it?',
  'Have you ever attended a meeting about scheduling another meeting?',
  'Have you ever pushed a door clearly labelled "pull"?',
  'Have you ever replied "sounds good" to something you did not read?',
];

export function certify(yes: number, total = QUESTIONS.length) {
  const pct = Math.round((yes / total) * 100);
  const level =
    pct >= 75
      ? 'Suspiciously Human'
      : pct >= 50
        ? 'Certified Organic'
        : pct >= 25
          ? 'Partially Biological'
          : 'Possibly a Very Organised Robot';
  return { pct, level };
}
