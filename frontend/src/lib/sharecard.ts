/** Locally generated share cards (canvas => PNG). No network, no private data: callers pass display text only. */
export type Card = {
  kicker: string; // small header e.g. "MEATLAB // FINANCIAL DAMAGE REPORT"
  title: string; // big text
  lines?: string[]; // body lines
  footer?: string; // defaults to MEATPROXY.SPACE
  theme?: 'beige' | 'terminal' | 'lime' | 'night';
};

const THEMES = {
  beige: { bg: '#eae6da', fg: '#20211e', dim: '#55554b', accent: '#d6f451', bar: '#20211e' },
  terminal: { bg: '#20211e', fg: '#eae6da', dim: '#a2a699', accent: '#d6f451', bar: '#d6f451' },
  lime: { bg: '#d6f451', fg: '#20211e', dim: '#3c4210', accent: '#20211e', bar: '#20211e' },
  night: { bg: '#151714', fg: '#eae6da', dim: '#a2a699', accent: '#c75d42', bar: '#c75d42' },
};

function wrap(ctx: CanvasRenderingContext2D, text: string, max: number): string[] {
  const out: string[] = [];
  let line = '';
  for (let word of text.split(/\s+/)) {
    // A single word wider than the card (a URL, a long name) is cut into pieces that fit.
    while (word.length > 1 && ctx.measureText(word).width > max) {
      // Longest prefix that fits, by binary search: one character at a time is quadratic and froze on long text.
      let lo = 1,
        hi = word.length - 1;
      while (lo < hi) {
        const mid = Math.ceil((lo + hi) / 2);
        if (ctx.measureText(word.slice(0, mid)).width > max) hi = mid - 1;
        else lo = mid;
      }
      const n = lo;
      if (line) {
        out.push(line);
        line = '';
      }
      out.push(word.slice(0, n));
      word = word.slice(n);
    }
    const next = line ? `${line} ${word}` : word;
    if (ctx.measureText(next).width > max && line) {
      out.push(line);
      line = word;
    } else line = next;
  }
  if (line) out.push(line);
  return out;
}

async function renderCard(card: Card, w = 1200, h = 630): Promise<HTMLCanvasElement> {
  await document.fonts?.ready;
  const t = THEMES[card.theme ?? 'beige'];
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  const ctx = c.getContext('2d')!;
  ctx.fillStyle = t.bg;
  ctx.fillRect(0, 0, w, h);
  ctx.strokeStyle = t.fg;
  ctx.lineWidth = 6;
  ctx.strokeRect(24, 24, w - 48, h - 48);
  ctx.fillStyle = t.bar;
  ctx.fillRect(24, 24, w - 48, 64);
  ctx.fillStyle = card.theme === 'terminal' || card.theme === 'lime' ? '#20211e' : t.bg;
  if (card.theme === 'night') ctx.fillStyle = '#fff';
  ctx.font = '600 26px "IBM Plex Mono", monospace';
  ctx.fillText(card.kicker.toUpperCase(), 52, 66);
  ctx.fillStyle = t.fg;
  let size = 72;
  ctx.font = `700 ${size}px "Space Grotesk", sans-serif`;
  let title = wrap(ctx, card.title, w - 120);
  while (title.length > 3 && size > 40) {
    size -= 6;
    ctx.font = `700 ${size}px "Space Grotesk", sans-serif`;
    title = wrap(ctx, card.title, w - 120);
  }
  if (title.length > 3) {
    // still too long at the smallest size: three lines, the last one ends in "…"
    let last = title[2]!;
    while (last && ctx.measureText(`${last}…`).width > w - 120) last = last.slice(0, -1);
    title = [title[0]!, title[1]!, `${last.trimEnd()}…`];
  }
  let y = 120 + size;
  for (const l of title) {
    ctx.fillText(l, 52, y);
    y += size * 1.08;
  }
  ctx.font = '400 28px "IBM Plex Mono", monospace';
  ctx.fillStyle = t.dim;
  y += 10;
  for (const raw of card.lines ?? []) {
    for (const l of wrap(ctx, raw, w - 120)) {
      if (y > h - 110) break;
      ctx.fillText(l, 52, y);
      y += 40;
    }
  }
  ctx.fillStyle = t.accent;
  ctx.fillRect(52, h - 92, 18, 18);
  ctx.fillStyle = t.fg;
  ctx.font = '600 24px "IBM Plex Mono", monospace';
  ctx.fillText((card.footer ?? 'MEATPROXY.SPACE').toUpperCase(), 84, h - 76);
  return c;
}

export async function downloadCard(card: Card, filename: string) {
  const canvas = await renderCard(card);
  const a = document.createElement('a');
  a.href = canvas.toDataURL('image/png');
  a.download = filename.endsWith('.png') ? filename : `${filename}.png`;
  a.click();
}

export async function downloadSvg(svg: string, filename: string, png = false, size = 512) {
  const blob = new Blob([svg], { type: 'image/svg+xml' });
  const url = URL.createObjectURL(blob);
  if (!png) {
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    return;
  }
  const img = new Image();
  await new Promise((ok, fail) => {
    img.onload = ok;
    img.onerror = fail;
    img.src = url;
  });
  const ratio = img.naturalHeight / img.naturalWidth || 1;
  const c = document.createElement('canvas');
  c.width = size;
  c.height = Math.round(size * ratio);
  const ctx = c.getContext('2d')!;
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(img, 0, 0, c.width, c.height);
  URL.revokeObjectURL(url);
  const a = document.createElement('a');
  a.href = c.toDataURL('image/png');
  a.download = filename;
  a.click();
}

export async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
}

export async function nativeShare(title: string, text: string, url: string): Promise<boolean> {
  if (!navigator.share) return false;
  try {
    await navigator.share({ title, text, url });
    return true;
  } catch {
    return false;
  }
}
