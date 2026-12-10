export const pad6 = (n: number) => String(n).padStart(6, '0');

export function utcTime(iso: string) {
  const d = new Date(iso);
  return `${String(d.getUTCHours()).padStart(2, '0')}:${String(d.getUTCMinutes()).padStart(2, '0')} UTC`;
}

export function date(iso: string) {
  return new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
}

export function ago(iso: string, now = Date.now()) {
  const s = Math.max(0, Math.round((now - new Date(iso).getTime()) / 1000));
  if (s < 60) return 'just now';
  const m = Math.round(s / 60);
  if (m < 60) return `${m}m ago`;
  const h = Math.round(m / 60);
  if (h < 48) return `${h}h ago`;
  const d = Math.round(h / 24);
  if (d < 60) return `${d}d ago`;
  return date(iso);
}

/** Same-site path for ?next= redirects. The URL parser decides, so tricks like "/\t/evil.com" fall back to "/". */
export function safeNext(raw: string | null, here: URL): string {
  try {
    const u = new URL(raw || '/', here);
    const path = u.pathname + u.search + u.hash;
    // Braces survive URL parsing in the query/fragment; the result is used as a {placeholder} redirect template.
    // A normalized path can still start with "//" ("/.//evil.com" → "//evil.com"): as a Location that is another site.
    return u.origin === here.origin && !/[{}]/.test(path) && !path.startsWith('//') ? path : '/';
  } catch {
    return '/'; // unparseable, e.g. "http://["
  }
}

/** Fills {placeholders} in a path template, URL-encoding each value; unknown keys become empty. */
export const fill = (tpl: string, data: Record<string, unknown>) =>
  tpl.replace(/\{(\w+)\}/g, (_, k) => encodeURIComponent(String(data[k] ?? '')));

/** Escapes text for HTML, XML and SVG, both between tags and inside quoted attributes. */
export const escapeHtml = (s: string) =>
  s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
