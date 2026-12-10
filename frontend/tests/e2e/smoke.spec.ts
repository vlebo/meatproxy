import { expect, test } from '@playwright/test';
import { PUBLIC_ROUTES } from '../../src/data/routes';

test('every public route renders without console errors', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('console', (m) => {
    if (m.type() === 'error') errors.push(`${page.url()}: ${m.text()}`);
  });
  for (const [path] of PUBLIC_ROUTES) {
    const res = await page.goto(path);
    expect(res?.status(), path).toBe(200);
    await expect(page.locator('h1').first(), path).toBeVisible();
  }
  for (const path of [
    '/secret',
    '/grass',
    '/coffee',
    '/monday',
    '/void',
    '/humans.txt',
    '/robots.txt',
    '/sitemap.xml',
    '/buttons/meat-powered.svg',
  ]) {
    expect((await page.goto(path))?.status(), path).toBe(200);
  }
  expect(errors).toEqual([]);
});

test('internal links on the homepage resolve', async ({ page, request }) => {
  await page.goto('/');
  const hrefs = await page
    .locator('a[href^="/"]')
    .evaluateAll((as) => [...new Set(as.map((a) => (a as HTMLAnchorElement).getAttribute('href')!))]);
  for (const href of hrefs) {
    if (href.startsWith('/haas')) continue; // separate HaaS app (repo root); covered by its own tests
    const r = await request.get(href, { maxRedirects: 3 });
    expect(r.status(), href).toBeLessThan(400);
  }
});

test('404 page', async ({ page }) => {
  for (const bad of ['/wall?page=1.5', '/wall?page=20000', '/daily?page=1001']) {
    expect((await page.goto(bad))?.status(), bad).toBe(404);
  }
  const res = await page.goto('/definitely-not-here');
  expect(res?.status()).toBe(404);
  await expect(page.getByRole('heading', { name: 'Human not found' })).toBeVisible();
});

test('theme switching persists', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: /switch theme/i }).click();
  const theme = await page.evaluate(() => document.documentElement.dataset.theme);
  expect(theme).not.toBe('system'); // the click changed something, or "persists" would prove nothing
  await page.reload();
  expect(await page.evaluate(() => document.documentElement.dataset.theme)).toBe(theme);
});

test('meatlab tools work without registration', async ({ page }) => {
  await page.goto('/lab/meeting-cost');
  await page.getByLabel('Participants').fill('10');
  await expect(page.getByText('€750', { exact: true })).toBeVisible();
  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Download PNG' }).click();
  expect((await download).suggestedFilename()).toBe('meatproxy-meeting-cost.png');

  await page.goto('/lab/corporate-translator');
  await expect(page.locator('.terminal')).toContainText("I don't want to deal with this now");

  await page.goto('/lab/human-uptime');
  await page.getByLabel('Hours of sleep').fill('20');
  await expect(page.getByRole('alert')).toContainText('24 hours');
});

test('mobile navigation @mobile', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Menu' }).click();
  await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'MeatLab' }).click();
  await expect(page).toHaveURL(/\/lab$/);
});
