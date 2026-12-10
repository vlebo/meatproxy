import { describe, expect, it } from 'vitest';
import config from '../../astro.config.mjs';

// Caddy no longer adds a CSP to community pages, so these directives must come from Astro itself.
describe('Content-Security-Policy', () => {
  const csp = config.security?.csp;
  const directives = typeof csp === 'object' ? (csp.directives ?? []) : [];

  it('is enabled with hash-based scripts', () => {
    expect(typeof csp).toBe('object');
    const scripts = typeof csp === 'object' ? (csp.scriptDirective?.resources ?? []) : [];
    expect(scripts).not.toContain("'unsafe-inline'"); // scripts stay hash-only
    expect(directives.some((d) => d.startsWith('script-src'))).toBe(false); // Astro owns script-src
  });

  it.each([
    "default-src 'self'",
    "frame-ancestors 'none'",
    "form-action 'self'",
    "base-uri 'self'",
    "object-src 'none'",
    "connect-src 'self'",
  ])('includes %s', (directive) => {
    expect(directives).toContain(directive);
  });
});
