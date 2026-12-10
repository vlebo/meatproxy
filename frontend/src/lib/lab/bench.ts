/** MeatBench scoring. Inputs are measured browser interactions; outputs are fictional classifications, not assessments. */
export type BenchScores = {
  reactionMs?: number;
  memorySpan?: number;
  wpm?: number;
  accuracy?: number;
  patternCorrect?: number;
  attentionHits?: number;
};

/** Share of the target typed right, by edit distance: one missed letter costs one letter, not the rest of the line. */
export function accuracy(typed: string, target: string): number {
  let prev = Array.from({ length: target.length + 1 }, (_, j) => j);
  for (let i = 1; i <= typed.length; i++) {
    const cur = [i];
    for (let j = 1; j <= target.length; j++)
      cur[j] = Math.min(prev[j]! + 1, cur[j - 1]! + 1, prev[j - 1]! + (typed[i - 1] === target[j - 1] ? 0 : 1));
    prev = cur;
  }
  return target.length ? Math.max(0, 1 - prev[target.length]! / target.length) : 1;
}

export function classify(s: BenchScores) {
  let points = 0,
    tests = 0;
  if (s.reactionMs !== undefined) {
    tests++;
    points += s.reactionMs < 250 ? 3 : s.reactionMs < 350 ? 2 : s.reactionMs < 500 ? 1 : 0;
  }
  if (s.memorySpan !== undefined) {
    tests++;
    points += s.memorySpan >= 8 ? 3 : s.memorySpan >= 6 ? 2 : s.memorySpan >= 4 ? 1 : 0;
  }
  if (s.wpm !== undefined) {
    tests++;
    const eff = s.wpm * (s.accuracy ?? 1);
    points += eff >= 70 ? 3 : eff >= 45 ? 2 : eff >= 25 ? 1 : 0;
  }
  if (s.patternCorrect !== undefined) {
    tests++;
    points += s.patternCorrect >= 5 ? 3 : s.patternCorrect >= 3 ? 2 : s.patternCorrect >= 1 ? 1 : 0;
  }
  if (s.attentionHits !== undefined) {
    tests++;
    points += s.attentionHits >= 9 ? 3 : s.attentionHits >= 6 ? 2 : s.attentionHits >= 3 ? 1 : 0;
  }
  const avg = tests ? points / tests : 0;
  const tiers = [
    ['Experimental Firmware', 'Diagnostics inconclusive. The hardware may still be booting.'],
    ['Highly Distractible Biological Node', 'Strong performance in noticing things that are not the task.'],
    ['Enterprise Meeting Processor', 'Optimised for sustained low-intensity throughput.'],
    ['Legacy Compute Instance', 'Reliable, well-documented, occasionally needs a reboot.'],
    ['Surprisingly Functional Meat', 'Biological infrastructure appears compatible with basic human operations.'],
    ['Caffeine-Optimised Human', 'Peak performance detected. Please confirm you are not three espressos in a trench coat.'],
  ] as const;
  const idx = tests === 0 ? 0 : Math.min(tiers.length - 1, Math.round((avg / 3) * (tiers.length - 1)));
  return { name: tiers[idx]![0], description: tiers[idx]![1], tests, score: Math.round((avg / 3) * 100) };
}
