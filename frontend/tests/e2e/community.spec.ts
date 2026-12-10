import { expect, test } from '@playwright/test';
import { human, join, login } from './helpers';

const id = Date.now().toString(36).slice(-6);
const { user, email, password } = human();

test.describe.serial('a human joins and participates', () => {
  test('register, verify, post, reply, sign, check in, logout', async ({ page }) => {
    await join(page, { user, email, password });

    // Wall
    await page.goto('/wall');
    await page.getByLabel(/transmit/).fill(`E2E transmission ${id}`);
    await page.getByRole('button', { name: 'Transmit' }).click();
    await expect(page.getByText(`E2E transmission ${id}`)).toBeVisible();
    const post = page.locator('article', { hasText: `E2E transmission ${id}` });
    await page.getByLabel(/transmit/).fill('abc'); // the counter survives the in-place refresh
    await expect(page.locator('#w-count')).toHaveText('3/500');
    await post.getByText('+ React').click(); // unused reactions sit behind "+ React"
    await post.getByRole('button', { name: /Relatable/ }).dblclick(); // counts once, no error dialog
    await expect(post.getByRole('button', { name: /Relatable/ })).toHaveAttribute('aria-pressed', 'true');
    await page.waitForTimeout(500);
    await expect(post.getByRole('button', { name: /Relatable/ }).locator('.n')).toHaveText('1');
    await expect(page.locator('dialog[open]')).toHaveCount(0);

    // Thread + reply
    await page.goto('/meatspace/new?channel=meta');
    await page.getByLabel('Title').fill(`E2E thread ${id}`);
    await page.getByLabel('Transmission').fill('Hello from **a test**.');
    await page.getByRole('button', { name: 'Transmit' }).click();
    await expect(page.getByRole('heading', { name: `E2E thread ${id}` })).toBeVisible();
    await expect(page.locator('.md strong')).toHaveText('a test');
    await page.getByLabel('Your reply (Markdown)').fill('A reply. It was DNS.');
    await page.route(
      '**/api/v1/**/replies',
      (r) => r.fulfill({ status: 422, contentType: 'application/json', body: '{"detail":"Too meaty."}' }),
      { times: 1 },
    );
    await page.getByRole('button', { name: 'Transmit reply' }).click();
    await expect(page.getByRole('alert').filter({ hasText: /\S/ })).toBeVisible(); // failures are announced
    await page.getByRole('button', { name: 'Transmit reply' }).click();
    await expect(page.locator('.md p', { hasText: 'A reply. It was DNS.' })).toBeVisible();
    expect(await page.evaluate(() => document.activeElement && document.activeElement !== document.body)).toBe(true);
    // The page keeps working after the in-place refresh.
    await page.getByRole('button', { name: 'Quote' }).first().click();
    await expect(page.locator('#quote-note')).toContainText(`Quoting ${user}`);
    const theme = await page.evaluate(() => document.documentElement.dataset.theme || 'system');
    await page.locator('#theme-toggle').click();
    expect(await page.evaluate(() => document.documentElement.dataset.theme)).not.toBe(theme);
    await page.setViewportSize({ width: 390, height: 800 });
    await page.getByRole('button', { name: 'Menu' }).click();
    await expect(page.locator('#site-nav')).toHaveClass(/open/);
    await page.setViewportSize({ width: 1280, height: 720 });

    // Search
    await page.goto(`/meatspace/search?q=${encodeURIComponent(`thread ${id}`)}`);
    await expect(page.getByRole('link', { name: `E2E thread ${id}` })).toBeVisible();

    // Guestbook (verified member => immediate). The form refuses submissions faster than 3s.
    await page.goto('/guestbook');
    await page.getByLabel('Message').fill(`Evidence ${id}`);
    await page.waitForTimeout(3200);
    await page.getByRole('button', { name: 'Sign the guestbook' }).click();
    await expect(page.getByText(`Evidence ${id}`).first()).toBeVisible(); // a member's entry is live: the page reloads with it
    await expect(page.getByLabel('Message')).toHaveValue('');

    // Daily
    await page.goto('/daily');
    await page.getByLabel(/Degraded/).check();
    await page.getByRole('button', { name: 'Transmit status' }).click();
    await expect(page.getByRole('button', { name: 'Update status' })).toBeVisible();

    // Manifesto
    await page.goto('/manifesto');
    await page.getByRole('button', { name: 'Sign the manifesto' }).click();
    await expect(page.getByRole('button', { name: 'Remove my signature' })).toBeVisible();

    // Profile edit
    await page.goto('/settings/profile');
    await page.getByLabel('Short biography').fill('Fixes DNS.');
    await page.getByRole('button', { name: 'Save configuration' }).click();
    await expect(page.getByText('Biological configuration saved.')).toBeVisible();
    await page.goto(`/meat/${user}`);
    await expect(page.getByText('Fixes DNS.').first()).toBeVisible();
    await expect(page.getByText('First Transmission')).toBeVisible();

    // Members cannot reach admin
    const admin = await page.goto('/admin');
    expect(admin?.status()).toBe(403);

    await page.goto('/logout');
    await page.getByRole('button', { name: 'Disconnect' }).click();
    await expect(page.getByRole('link', { name: 'Join the Network' })).toBeVisible();
  });

  test('anonymous guestbook entries wait for moderation', async ({ page }) => {
    await page.goto('/guestbook');
    await page.getByLabel('Name').fill('Anonymous Human');
    await page.getByLabel('Message').fill(`Anon ${id}`);
    await page.waitForTimeout(3200);
    await page.getByRole('button', { name: 'Sign the guestbook' }).click();
    await expect(page.getByText(/A Meatkeeper will review it/)).toBeVisible();
    await page.reload();
    await expect(page.getByText(`Anon ${id}`)).toHaveCount(0);
  });

  test('settings require login', async ({ page }) => {
    await page.goto('/settings/profile');
    await expect(page).toHaveURL(/\/login\?next=/);
  });

  test('account deletion', async ({ page }) => {
    await login(page, user, password);
    await page.goto('/settings/privacy');
    await page.getByLabel('Confirm with your password').fill(password);
    await page.getByRole('button', { name: 'Delete my account' }).click();
    await page.locator('dialog[open]').getByRole('button', { name: 'OK' }).click(); // themed confirm, not window.confirm
    await expect(page).toHaveURL(/\/$/);
    expect((await page.goto(`/meat/${user}`))?.status()).toBe(404);
  });
});
