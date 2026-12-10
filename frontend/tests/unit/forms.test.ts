import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';

// A <form data-api> without method="post" falls back to a native GET before enhance.ts binds it (or without JS),
// which puts every field, passwords included, into the URL, browser history and access logs.
function astroFiles(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
    e.isDirectory() ? astroFiles(join(dir, e.name)) : e.name.endsWith('.astro') ? [join(dir, e.name)] : [],
  );
}

describe('API forms', () => {
  const forms = astroFiles('src').flatMap((f) =>
    (readFileSync(f, 'utf8').match(/<form\b[^>]*\bdata-api\b[^>]*>/g) ?? []).map((tag) => ({ f, tag })),
  );

  it('are found (guards against the scan silently matching nothing)', () => {
    expect(forms.length).toBeGreaterThan(30);
  });

  it('all declare method="post"', () => {
    expect(forms.filter(({ tag }) => !/\smethod="post"/.test(tag))).toEqual([]);
  });
});
