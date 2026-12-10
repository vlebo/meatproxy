/**
 * In-memory fixed-window rate limiter for the mock API.
 * shortcut: per-process memory, resets on restart and is not shared between replicas; use the proxy or Redis if you ever run more than one container.
 */
export interface RateLimiter {
  check(key: string, now?: number): { allowed: boolean; retryAfter: number };
}

export function createRateLimiter(limit: number, windowMs: number, maxKeys = 10_000): RateLimiter {
  const hits = new Map<string, { count: number; reset: number }>();
  // Drop expired windows every window, so an address is kept at most two windows (the privacy page says so).
  const sweep = setInterval(() => {
    const now = Date.now();
    for (const [k, v] of hits) if (v.reset <= now) hits.delete(k);
  }, windowMs);
  sweep.unref?.();
  return {
    check(key, now = Date.now()) {
      let e = hits.get(key);
      if (!e || e.reset <= now) {
        if (hits.size >= maxKeys) {
          // Expired windows first; only if still full drop the oldest, so a client blocked right now keeps its window.
          for (const [k, v] of hits) if (v.reset <= now) hits.delete(k);
          for (const k of hits.keys()) {
            if (hits.size < maxKeys) break;
            hits.delete(k);
          }
        }
        e = { count: 0, reset: now + windowMs };
        hits.delete(key); // re-insert: Map order then follows window start, which the eviction above relies on
        hits.set(key, e);
      }
      e.count += 1;
      return {
        allowed: e.count <= limit,
        retryAfter: Math.ceil((e.reset - now) / 1000),
      };
    },
  };
}

/**
 * The address to rate-limit by. X-Forwarded-For is trusted only behind our own proxy, and then its *rightmost* entry:
 * that is the one the nearest proxy added. Entries to its left come from the client, which can put anything there.
 * (Behind the production Caddy, which replaces the header, there is only one entry, so both ends agree.)
 */
export function clientKey(forwardedFor: string | null, trustProxy: boolean, socketAddress: () => string): string {
  if (trustProxy && forwardedFor) {
    const hop = forwardedFor.split(',').at(-1)!.trim();
    if (hop) return bucket(hop);
  }
  try {
    return bucket(socketAddress());
  } catch {
    return 'unknown';
  }
}

/**
 * One rate-limit bucket per IPv4 address, but per /64 for IPv6: a single host usually owns a whole /64 and could
 * otherwise rotate through addresses to dodge the limit.
 */
export function bucket(ip: string): string {
  const addr = ip.replace(/%.*$/, ''); // zone id
  if (!addr.includes(':')) return addr;
  const mapped = addr.match(/^::ffff:(\d+\.\d+\.\d+\.\d+)$/i);
  if (mapped) return mapped[1]!;
  const [head = '', tail = ''] = addr.split('::');
  const h = head ? head.split(':') : [];
  const t = tail ? tail.split(':') : [];
  const groups = [...h, ...Array<string>(Math.max(0, 8 - h.length - t.length)).fill('0'), ...t];
  return `${groups
    .slice(0, 4)
    .map((g) => g.toLowerCase().replace(/^0+(?=.)/, ''))
    .join(':')}::/64`;
}
