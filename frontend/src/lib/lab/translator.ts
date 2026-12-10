/** Curated dictionary. Not AI: phrases are matched literally (case-insensitive). */
export const DICTIONARY: [string, string][] = [
  ["let's circle back", "I don't want to deal with this now"],
  ['we need alignment', 'nobody agrees'],
  ['strategic realignment', 'the previous strategy failed'],
  ['resource optimization', 'someone is about to get more work'],
  ['quick sync', 'unexpected meeting'],
  ['low-hanging fruit', 'the easy part'],
  ['actionable insights', 'things we should probably do'],
  ['leverage synergies', 'put unrelated words together'],
  ['take this offline', 'stop discussing this in front of everyone'],
  ['we are a family', 'boundaries may be an issue'],
  ['per my last email', 'read your email'],
  ['bandwidth', 'time or energy'],
  ['going forward', 'from now on'],
  ['deep dive', 'long meeting'],
  ['move the needle', 'change anything at all'],
  ['paradigm shift', 'a new slide template'],
  ['touch base', 'talk'],
  ['value-add', 'thing'],
  ['best practices', 'what we did last time'],
  ['thought leadership', 'opinions with a logo'],
  ['ping me', 'send me a message I will ignore'],
  ['action item', 'chore'],
  ['stakeholders', 'people who will complain later'],
  ['we are pivoting', 'we have no idea'],
  ['it is what it is', 'I have given up'],
  ['moving forward', 'please forget what just happened'],
  ['out of scope', 'not my problem'],
  ['open door policy', 'my door is closed'],
  ['fast-paced environment', 'chaos'],
  ['competitive salary', 'below market rate'],
];

const escapeRe = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

export function translate(text: string, direction: 'corporate-to-human' | 'human-to-corporate') {
  const pairs = direction === 'corporate-to-human' ? DICTIONARY : DICTIONARY.map(([a, b]) => [b, a] as [string, string]);
  // Longest phrases first so "moving forward" doesn't get eaten by "forward".
  const sorted = [...pairs].sort((a, b) => b[0].length - a[0].length);
  let out = text.replace(/[‘’]/g, "'"); // phones type curly apostrophes: "let’s" must match "let's"
  const hits: string[] = [];
  for (const [from, to] of sorted) {
    const re = new RegExp(`\\b${escapeRe(from)}\\b`, 'gi');
    if (re.test(out)) {
      hits.push(from);
      out = out.replace(re, to);
    }
  }
  return { output: out, matched: hits };
}

export const FALLBACK_CORPORATE = (s: string) =>
  `Going forward, let's leverage synergies to touch base on "${s.trim().slice(0, 120)}" and circle back with actionable insights.`;
