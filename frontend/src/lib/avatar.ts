import { escapeHtml } from './format';
/**
 * Deterministic 16×16 pixel avatars. Same config => same SVG, on server and in the browser.
 * Missing options are derived from the seed, so every account has an avatar without configuring one.
 */
export type AvatarConfig = Partial<Record<'base' | 'palette' | 'head' | 'glasses' | 'hat' | 'accessory' | 'bg', number>> & {
  seed?: string;
};

export const SKINS = ['#f1c9a5', '#e0ac85', '#c68863', '#9a6544', '#6b4430', '#d6f451'];
export const SHIRTS = ['#c75d42', '#46734d', '#20211e', '#d9a441', '#5a6fa8', '#8a5aa8', '#eae6da', '#d6f451'];
export const BGS = ['#ddd9ce', '#d6f451', '#c75d42', '#20211e', '#9fc1c7', '#e9ac62'];
const HAIR = '#2b2118';
export const OPTIONS = {
  base: SKINS.length,
  palette: SHIRTS.length,
  head: 6,
  glasses: 4,
  hat: 5,
  accessory: 4,
  bg: BGS.length,
} as const;
export const LABELS: Record<keyof typeof OPTIONS, string[]> = {
  base: ['Peach', 'Tan', 'Bronze', 'Umber', 'Deep', 'Experimental'],
  palette: ['Raw meat', 'Moss', 'Terminal', 'Mustard', 'Corporate blue', 'Grape', 'Beige', 'Toxic lime'],
  head: ['Bald (aerodynamic)', 'Short', 'Messy', 'Long', 'Mohawk', 'Bun'],
  glasses: ['None', 'Round', 'Square', 'Sunglasses'],
  hat: ['None', 'Beanie', 'Cap', 'Propeller', 'Hard hat'],
  accessory: ['None', 'Coffee mug', 'Headset', 'Mustache'],
  bg: ['Paper', 'Lime', 'Meat', 'Void', 'Sky', 'Sunset'],
};

export function hash(s: string): number {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
  return h >>> 0;
}

export function resolve(cfg: AvatarConfig): Required<Omit<AvatarConfig, 'seed'>> {
  const h = hash(cfg.seed ?? 'meat');
  const pick = (k: keyof typeof OPTIONS, shift: number) => {
    const v = cfg[k];
    return typeof v === 'number' && v >= 0 && v < OPTIONS[k] ? v : (h >>> shift) % OPTIONS[k];
  };
  return {
    base: pick('base', 0) % 5, // seed never picks "experimental"; users may choose it
    palette: pick('palette', 3),
    head: pick('head', 6),
    glasses: pick('glasses', 9) % 3,
    hat: pick('hat', 12) % 3,
    accessory: pick('accessory', 15) % 2,
    bg: pick('bg', 18),
    ...Object.fromEntries(
      Object.entries(cfg).filter(([k, v]) => k !== 'seed' && typeof v === 'number' && v < OPTIONS[k as keyof typeof OPTIONS]),
    ),
  } as Required<Omit<AvatarConfig, 'seed'>>;
}

type Px = [number, number, number, number, string]; // x, y, w, h, colour

export function pixels(cfg: AvatarConfig): Px[] {
  const c = resolve(cfg);
  const skin = SKINS[c.base]!,
    shirt = SHIRTS[c.palette]!,
    out: Px[] = [];
  out.push([0, 0, 16, 16, BGS[c.bg]!]);
  out.push([3, 13, 10, 3, shirt], [2, 14, 12, 2, shirt]); // shoulders
  out.push([7, 11, 2, 2, skin]); // neck
  out.push([4, 4, 8, 8, skin], [3, 6, 1, 3, skin], [12, 6, 1, 3, skin]); // head + ears
  out.push([6, 7, 1, 1, '#20211e'], [9, 7, 1, 1, '#20211e'], [7, 10, 2, 1, '#7a3b2e']); // eyes + mouth
  const hair: Record<number, Px[]> = {
    0: [],
    1: [[4, 3, 8, 2, HAIR]],
    2: [
      [3, 3, 10, 2, HAIR],
      [4, 2, 2, 1, HAIR],
      [9, 2, 2, 1, HAIR],
      [3, 5, 1, 1, HAIR],
    ],
    3: [
      [4, 3, 8, 2, HAIR],
      [3, 4, 1, 7, HAIR],
      [12, 4, 1, 7, HAIR],
    ],
    4: [[7, 1, 2, 4, '#c75d42']],
    5: [
      [4, 3, 8, 2, HAIR],
      [7, 1, 2, 2, HAIR],
    ],
  };
  out.push(...(hair[c.head] ?? []));
  if (c.glasses === 1)
    out.push([5, 6, 3, 1, '#20211e'], [8, 6, 3, 1, '#20211e'], [5, 8, 3, 1, '#20211e'], [8, 8, 3, 1, '#20211e']);
  if (c.glasses === 2)
    out.push([5, 6, 6, 1, '#20211e'], [5, 7, 1, 1, '#20211e'], [7, 7, 2, 1, '#20211e'], [10, 7, 1, 1, '#20211e']);
  if (c.glasses === 3) out.push([5, 7, 2, 1, '#20211e'], [9, 7, 2, 1, '#20211e'], [7, 7, 2, 1, '#20211e']);
  if (c.hat === 1) out.push([4, 2, 8, 3, shirt], [4, 4, 8, 1, '#20211e']);
  if (c.hat === 2) out.push([4, 2, 8, 2, '#c75d42'], [10, 4, 4, 1, '#c75d42']);
  if (c.hat === 3) out.push([4, 2, 8, 2, '#5a6fa8'], [7, 1, 2, 1, '#d6f451'], [5, 0, 6, 1, '#d6f451']);
  if (c.hat === 4) out.push([3, 2, 10, 3, '#d9a441'], [2, 4, 12, 1, '#d9a441']);
  if (c.accessory === 1) out.push([12, 11, 3, 3, '#eae6da'], [15, 12, 1, 1, '#eae6da'], [12, 11, 3, 1, '#6b4430']);
  if (c.accessory === 2)
    out.push([3, 5, 1, 4, '#20211e'], [12, 5, 1, 4, '#20211e'], [4, 3, 8, 1, '#20211e'], [4, 9, 3, 1, '#20211e']);
  if (c.accessory === 3) out.push([6, 9, 4, 1, HAIR]);
  return out;
}

export function avatarSvg(cfg: AvatarConfig, size = 64, title = 'Biological representation'): string {
  const rects = pixels(cfg)
    .map(([x, y, w, h, f]) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${f}"/>`)
    .join('');
  const t = escapeHtml(title);
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" width="${size}" height="${size}" shape-rendering="crispEdges" ${t ? `role="img" aria-label="${t}"><title>${t}</title>` : 'aria-hidden="true">'}${rects}</svg>`;
}
