import { escapeHtml as esc } from '../lib/format';
/** Original 88×31 website buttons, generated as SVG (and pre-rendered to PNG by scripts/build-assets.mjs). */
export type Btn = {
  slug: string;
  top: string;
  bottom: string;
  bg: string;
  fg: string;
  edge: string;
  alt: string;
  style?: 'split' | 'stripe' | 'chip';
};

export const BUTTONS: Btn[] = [
  {
    slug: 'meat-powered',
    top: 'MEAT',
    bottom: 'POWERED',
    bg: '#c75d42',
    fg: '#f5f2e9',
    edge: '#20211e',
    alt: 'Meat powered',
    style: 'chip',
  },
  {
    slug: '100-human',
    top: '100%',
    bottom: 'HUMAN',
    bg: '#d6f451',
    fg: '#20211e',
    edge: '#20211e',
    alt: '100% human',
    style: 'split',
  },
  { slug: 'carbon64', top: 'CARBON', bottom: '64', bg: '#20211e', fg: '#d6f451', edge: '#d6f451', alt: 'Carbon64 architecture' },
  {
    slug: 'no-gpu-required',
    top: 'NO GPU',
    bottom: 'REQUIRED',
    bg: '#eae6da',
    fg: '#20211e',
    edge: '#20211e',
    alt: 'No GPU required',
    style: 'stripe',
  },
  { slug: 'touch-grass', top: 'TOUCH', bottom: 'GRASS', bg: '#46734d', fg: '#f5f2e9', edge: '#20211e', alt: 'Touch grass' },
  {
    slug: 'best-viewed-with-eyes',
    top: 'BEST VIEWED',
    bottom: 'WITH EYES',
    bg: '#f5f2e9',
    fg: '#20211e',
    edge: '#c75d42',
    alt: 'Best viewed with eyes',
  },
  {
    slug: 'humanity-beta',
    top: 'HUMANITY',
    bottom: 'BETA',
    bg: '#d9a441',
    fg: '#20211e',
    edge: '#20211e',
    alt: 'Humanity beta',
    style: 'stripe',
  },
  { slug: 'legacy-human', top: 'LEGACY', bottom: 'HUMAN', bg: '#55554b', fg: '#eae6da', edge: '#20211e', alt: 'Legacy human' },
  {
    slug: 'independent-web',
    top: 'INDEPENDENT',
    bottom: 'WEB',
    bg: '#20211e',
    fg: '#eae6da',
    edge: '#c75d42',
    alt: 'Independent web',
    style: 'split',
  },
  {
    slug: 'meatproxy-member',
    top: 'MEATPROXY',
    bottom: 'MEMBER',
    bg: '#c75d42',
    fg: '#20211e',
    edge: '#20211e',
    alt: 'MeatProxy member',
    style: 'chip',
  },
  {
    slug: 'no-algorithm-inside',
    top: 'NO ALGORITHM',
    bottom: 'INSIDE',
    bg: '#d6f451',
    fg: '#20211e',
    edge: '#20211e',
    alt: 'No algorithm inside',
  },
  {
    slug: 'this-could-be-an-email',
    top: 'THIS COULD',
    bottom: 'BE AN EMAIL',
    bg: '#eae6da',
    fg: '#a8452d',
    edge: '#a8452d',
    alt: 'This could be an email',
  },
  {
    slug: 'organic-nonsense',
    top: 'ORGANIC',
    bottom: 'NONSENSE',
    bg: '#46734d',
    fg: '#d6f451',
    edge: '#20211e',
    alt: 'Organic nonsense',
    style: 'split',
  },
  {
    slug: 'still-biological',
    top: 'STILL',
    bottom: 'BIOLOGICAL',
    bg: '#20211e',
    fg: '#c75d42',
    edge: '#c75d42',
    alt: 'Still biological',
  },
  {
    slug: 'free-range-meat',
    top: 'FREE RANGE',
    bottom: 'MEAT',
    bg: '#e9ac62',
    fg: '#20211e',
    edge: '#20211e',
    alt: 'Free range meat',
    style: 'chip',
  },
];

export function buttonSvg(b: Btn): string {
  const font = `font-family="Silkscreen, 'IBM Plex Mono', monospace"`;
  let deco = '';
  if (b.style === 'split')
    deco = `<rect x="1" y="1" width="22" height="29" fill="${b.edge}"/><rect x="5" y="8" width="14" height="14" fill="${b.bg}"/><rect x="9" y="12" width="6" height="6" fill="${b.edge}"/>`;
  if (b.style === 'stripe')
    deco = `<g fill="${b.edge}" opacity=".9">${Array.from({ length: 12 }, (_, i) => `<rect x="${i * 8}" y="26" width="4" height="4"/>`).join('')}</g>`;
  if (b.style === 'chip')
    deco = `<rect x="3" y="7" width="16" height="16" fill="${b.edge}"/><rect x="6" y="10" width="10" height="10" fill="${b.bg}"/><rect x="7" y="4" width="2" height="3" fill="${b.edge}"/><rect x="13" y="4" width="2" height="3" fill="${b.edge}"/><rect x="7" y="23" width="2" height="3" fill="${b.edge}"/><rect x="13" y="23" width="2" height="3" fill="${b.edge}"/>`;
  const cx = b.style === 'split' || b.style === 'chip' ? 55 : 44;
  const maxW = b.style === 'split' || b.style === 'chip' ? 60 : 82;
  const fs = (t: string) => Math.min(9, Math.floor(maxW / (t.length * 0.82)));
  return (
    `<svg xmlns="http://www.w3.org/2000/svg" width="88" height="31" viewBox="0 0 88 31" shape-rendering="crispEdges" role="img" aria-label="${esc(b.alt)}"><title>${esc(b.alt)}</title>` +
    `<rect width="88" height="31" fill="${b.edge}"/><rect x="1" y="1" width="86" height="29" fill="${b.bg}"/>${deco}` +
    `<text x="${cx}" y="13" text-anchor="middle" ${font} font-size="${fs(b.top)}" fill="${b.fg}">${esc(b.top)}</text>` +
    `<text x="${cx}" y="${b.style === 'stripe' ? 23 : 25}" text-anchor="middle" ${font} font-size="${fs(b.bottom)}" fill="${b.fg}">${esc(b.bottom)}</text></svg>`
  );
}
