import { expect, test, type Page } from '@playwright/test';

const BASE = (process.env.BASE_PATH ?? '/').replace(/\/$/, '');

function trackErrors(page: Page) {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('console', (m) => {
    if (m.type() === 'error') errors.push(m.text());
  });
  return errors;
}

const PAGES = [
  '/',
  '/instances',
  '/instances/h3.devops',
  '/pricing',
  '/console',
  '/terminal',
  '/playground',
  '/benchmarks',
  '/status',
  '/security',
  '/careers',
  '/about',
  '/changelog',
  '/products/human-compute',
  '/legal/terms',
  '/legal/privacy',
  '/legal/cookies',
  '/legal/acceptable-use',
  '/legal/sla',
  '/docs/',
];

test.describe('pages', () => {
  for (const path of PAGES) {
    test(`${path} renders without browser errors`, async ({ page }) => {
      const errors = trackErrors(page);
      const res = await page.goto('.' + path);
      expect(res?.status()).toBe(200);
      await expect(page.locator('h1').first()).toBeVisible();
      await page.waitForLoadState('networkidle');
      expect(errors).toEqual([]);
    });
  }

  test('homepage hero and sections', async ({ page }) => {
    await page.goto('./');
    await expect(page.getByRole('heading', { level: 1 })).toContainText('The cloud was a mistake.');
    await expect(page.getByText('Introducing organic intelligence.')).toBeVisible();
    await expect(page.getByRole('table').filter({ hasText: 'Garbage collection' })).toBeVisible();
    await page.getByRole('tab', { name: 'Python' }).click();
    await expect(page.getByRole('tabpanel').filter({ hasText: 'import requests' })).toBeVisible();
  });

  test('main navigation works', async ({ page }) => {
    await page.goto('./');
    await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Pricing' }).click();
    await expect(page).toHaveURL(/\/pricing$/);
    await page.getByRole('navigation', { name: 'Main' }).getByText('Company').click();
    await page.getByRole('link', { name: 'Careers' }).first().click();
    await expect(page).toHaveURL(/\/careers$/);
  });

  test('404 page', async ({ page }) => {
    const res = await page.goto('./this-human-does-not-exist');
    expect(res?.status()).toBe(404);
    await expect(page.getByRole('heading', { name: '404: Human not found' })).toBeVisible();
    await expect(page.getByRole('link', { name: 'Return to civilization' })).toHaveAttribute('href', BASE + '/');
  });

  test('Night Shift Mode toggles and is shared with the docs', async ({ page }) => {
    await page.emulateMedia({ colorScheme: 'light' });
    await page.goto('./');
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
    await page.getByRole('button', { name: 'Toggle Night Shift Mode' }).click();
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
    await page.goto('./docs/');
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  });

  test('sets no cookies', async ({ page, context }) => {
    await page.goto('./');
    await page.goto('./console');
    expect(await context.cookies()).toEqual([]);
  });
});

test.describe('mobile @mobile', () => {
  test('mobile navigation opens and navigates @mobile', async ({ page }) => {
    await page.goto('./');
    const menu = page.getByRole('button', { name: 'Open menu' });
    await expect(menu).toBeVisible();
    await menu.click();
    const nav = page.getByRole('navigation', { name: 'Mobile' });
    await expect(nav).toBeVisible();
    await nav.getByRole('link', { name: 'Status' }).click();
    await expect(page).toHaveURL(/\/status$/);
  });

  test('tables scroll instead of overflowing the page @mobile', async ({ page }) => {
    await page.goto('./pricing');
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow).toBeLessThanOrEqual(1);
  });
});
