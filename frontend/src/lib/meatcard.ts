import { escapeHtml as esc } from './format';
/** Meat ID card as SVG (600×340). Only fields passed in appear on the card: callers choose what is public. */
import { pixels, type AvatarConfig } from './avatar';

export type CardTheme = 'terminal' | 'retro' | 'beige' | 'pixel' | 'night';
export const CARD_THEMES: Record<
  CardTheme,
  { label: string; bg: string; fg: string; dim: string; bar: string; barFg: string; accent: string }
> = {
  terminal: {
    label: 'Terminal',
    bg: '#20211e',
    fg: '#d6f451',
    dim: '#a2a699',
    bar: '#000000',
    barFg: '#d6f451',
    accent: '#d6f451',
  },
  retro: {
    label: 'Retro ID card',
    bg: '#f5f2e9',
    fg: '#20211e',
    dim: '#55554b',
    bar: '#c75d42',
    barFg: '#f5f2e9',
    accent: '#c75d42',
  },
  beige: {
    label: 'Beige spec sheet',
    bg: '#eae6da',
    fg: '#20211e',
    dim: '#55554b',
    bar: '#20211e',
    barFg: '#eae6da',
    accent: '#d6f451',
  },
  pixel: {
    label: 'Pixel art',
    bg: '#d6f451',
    fg: '#20211e',
    dim: '#3c4210',
    bar: '#20211e',
    barFg: '#d6f451',
    accent: '#c75d42',
  },
  night: {
    label: 'Night Shift',
    bg: '#151714',
    fg: '#eae6da',
    dim: '#a2a699',
    bar: '#292d26',
    barFg: '#eae6da',
    accent: '#e9ac62',
  },
};

export type CardData = {
  id: string;
  alias: string;
  rows: [string, string][];
  avatar: AvatarConfig;
  theme: CardTheme;
  stamp?: string;
};

const clip = (s: string, n: number) => (s.length > n ? `${s.slice(0, n - 1)}…` : s);

export function cardSvg(d: CardData): string {
  const t = CARD_THEMES[d.theme] ?? CARD_THEMES.beige;
  const px = pixels(d.avatar)
    .map(([x, y, w, h, f]) => `<rect x="${x * 9}" y="${y * 9}" width="${w * 9}" height="${h * 9}" fill="${f}"/>`)
    .join('');
  const rows = d.rows
    .slice(0, 7)
    .map(
      ([k, v], i) =>
        `<text x="214" y="${128 + i * 26}" font-family="IBM Plex Mono, monospace" font-size="12" fill="${t.dim}">${esc(k.toUpperCase())}</text>` +
        `<text x="350" y="${128 + i * 26}" font-family="IBM Plex Mono, monospace" font-size="13" font-weight="600" fill="${t.fg}">${esc(clip(v, 26))}</text>`,
    )
    .join('');
  return (
    `<svg xmlns="http://www.w3.org/2000/svg" width="600" height="340" viewBox="0 0 600 340" role="img" aria-label="Meat ID card for ${esc(d.alias)}">` +
    `<rect width="600" height="340" fill="${t.bg}"/><rect x="6" y="6" width="588" height="328" fill="none" stroke="${t.fg}" stroke-width="3"/>` +
    `<rect x="6" y="6" width="588" height="40" fill="${t.bar}"/>` +
    `<text x="24" y="32" font-family="IBM Plex Mono, monospace" font-weight="600" font-size="14" letter-spacing="2" fill="${t.barFg}">MEATPROXY // BIOLOGICAL IDENTITY</text>` +
    `<text x="576" y="32" text-anchor="end" font-family="IBM Plex Mono, monospace" font-size="13" fill="${t.barFg}">${esc(d.id)}</text>` +
    `<g transform="translate(30,70)"><rect x="-3" y="-3" width="150" height="150" fill="${t.fg}"/><g shape-rendering="crispEdges">${px}</g></g>` +
    `<text x="214" y="92" font-family="Space Grotesk, sans-serif" font-weight="700" font-size="28" fill="${t.fg}">${esc(clip(d.alias, 22))}</text>` +
    rows +
    `<rect x="30" y="252" width="144" height="26" fill="${t.accent}"/><text x="102" y="270" text-anchor="middle" font-family="IBM Plex Mono, monospace" font-weight="600" font-size="11" fill="#20211e">${esc(d.stamp ?? 'SELF-DECLARED HUMAN')}</text>` +
    `<line x1="24" y1="298" x2="576" y2="298" stroke="${t.dim}" stroke-dasharray="4 4"/>` +
    `<text x="24" y="320" font-family="IBM Plex Mono, monospace" font-size="11" fill="${t.dim}">SPECIES: HOMO SAPIENS · ARCH: CARBON64 · NO GPU REQUIRED</text>` +
    `<text x="576" y="320" text-anchor="end" font-family="IBM Plex Mono, monospace" font-weight="600" font-size="11" fill="${t.fg}">MEATPROXY.SPACE</text></svg>`
  );
}

export const cardText = (d: CardData) =>
  [
    'MEATPROXY // BIOLOGICAL IDENTITY',
    '',
    `MEAT ID: ${d.id}`,
    `ALIAS: ${d.alias}`,
    ...d.rows.map(([k, v]) => `${k.toUpperCase()}: ${v}`),
    '',
    'SELF-DECLARED HUMAN // MEATPROXY.SPACE',
  ].join('\n');
