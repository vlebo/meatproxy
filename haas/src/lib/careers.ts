export interface QuizAnswers {
  family: string;
  caffeine: string;
  hours: string;
  meetings: string;
  motivation: string;
  excuse: string;
}

const FAMILY_TYPE: Record<string, string> = {
  'General Purpose': 'h2.standard',
  'Compute Optimized': 'h3.devops',
  'Memory Optimized': 'h3.memory',
  'Caffeine Optimized': 'h2.caffeine',
  'Management Optimized': 'h5.executive',
  'Creative Workloads': 'h2.creative',
};

/** Deterministic: same answers, same report. */
export function compatibilityReport(a: QuizAnswers): string {
  const type = FAMILY_TYPE[a.family] ?? 'h2.standard';
  const tolerance =
    { None: 'Insufficient', Low: 'Insufficient', Medium: 'Adequate', Unlimited: 'Excessive' }[a.meetings] ?? 'Unknown';
  const managementFit = a.meetings === 'Unlimited' || a.family === 'Management Optimized';
  const enterprise =
    a.motivation === 'Mortgage' || a.motivation === 'Fear' ? 'High' : a.motivation === 'Spite' ? 'Concerning' : 'Questionable';
  const production =
    a.caffeine !== 'None' && a.hours !== 'Nocturnal (22–06)' ? 'Suitable for production.' : 'Suitable for staging.';
  return [
    'BIOLOGICAL COMPATIBILITY REPORT',
    '',
    `Instance type:            ${type}`,
    `Caffeine dependency:      ${a.caffeine}`,
    `Operating hours:          ${a.hours}`,
    `Meeting tolerance:        ${tolerance}`,
    `Motivation source:        ${a.motivation}`,
    `Enterprise compatibility: ${enterprise}`,
    `Excuse module:            "${a.excuse}" (pre-installed)`,
    '',
    'RESULT:',
    production,
    managementFit ? 'Suitable for management.' : 'Unsuitable for management.',
    '',
    'This report is fictional. No data was collected.',
  ].join('\n');
}
