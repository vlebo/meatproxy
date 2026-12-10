import { describe, expect, it } from 'vitest';
import { fill, safeNext } from '../../src/lib/format';

describe('safeNext', () => {
  const here = new URL('https://meatproxy.space/login?next=x');
  it('keeps same-site paths', () => {
    expect(safeNext('/meatspace/new?channel=a#top', here)).toBe('/meatspace/new?channel=a#top');
    expect(safeNext(null, here)).toBe('/');
  });
  it('rejects other sites, including tricks browsers normalize', () => {
    for (const raw of [
      '//evil.com',
      '/\\evil.com',
      '/\t/evil.com',
      '/\n/evil.com',
      'https://evil.com',
      'javascript:alert(1)',
      'http://[',
      '/.//evil.com',
      '/./\\evil.com',
      '/x/..//evil.com',
      '/%2e//evil.com',
    ])
      expect(safeNext(raw, here)).toBe('/');
  });
});

describe('safeNext placeholders', () => {
  const here = new URL('https://meatproxy.space/login');
  it('rejects braces, which would become {placeholders} in the post-login redirect template', () => {
    for (const raw of ['/x?q={password}', '/x#{password}', '/x?a=1&b={identifier}']) expect(safeNext(raw, here)).toBe('/');
  });
  it('keeps braces in the path harmless: the parser percent-encodes them', () => {
    expect(safeNext('/{password}', here)).toBe('/%7Bpassword%7D');
  });
});

describe('fill', () => {
  it('URL-encodes values and empties unknown keys', () => {
    expect(fill('/meatspace/thread/{slug}', { slug: '12-a b' })).toBe('/meatspace/thread/12-a%20b');
    expect(fill('/x/{password}', {})).toBe('/x/');
  });
});
