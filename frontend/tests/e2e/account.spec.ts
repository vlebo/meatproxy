import { expect, test } from '@playwright/test';
import { human, join, login, mailLink } from './helpers';

// Staff can't sign up: create one in the stack under test and pass its credentials, e.g.
//   docker compose -f infrastructure/compose.dev.yml exec backend uv run python -m app.cli create-admin
const ADMIN_USER = process.env.E2E_ADMIN_USER;
const ADMIN_PASSWORD = process.env.E2E_ADMIN_PASSWORD;

const member = human();
const newPassword = `e2e ${crypto.randomUUID()}`;
const post = `E2E reported ${member.user}`;

test.describe.serial('accounts and moderation', () => {
  test('password reset through the emailed link', async ({ page }) => {
    await join(page, member);
    await page.context().clearCookies();

    await page.goto('/forgot-password');
    await page.getByLabel('Email').fill(member.email);
    await page.getByRole('button', { name: 'Send reset link' }).click();
    await expect(page.getByRole('status').filter({ hasText: /\S/ })).toBeVisible();

    await page.goto(await mailLink(page, member.email, '/reset-password'));
    await page.getByLabel('New password').fill(newPassword);
    await page.getByLabel('Confirm', { exact: true }).fill(newPassword);
    await page.getByRole('button', { name: 'Update password' }).click();
    await expect(page).toHaveURL(/\/login\?reset=1/);

    await login(page, member.user, newPassword);
    await page.goto('/wall');
    await page.getByLabel(/transmit/).fill(post);
    await page.getByRole('button', { name: 'Transmit' }).click();
    await expect(page.getByText(post)).toBeVisible();
  });

  test('staff hide a reported post and it is gone for everyone else', async ({ page, browser }) => {
    test.skip(!ADMIN_USER || !ADMIN_PASSWORD, 'set E2E_ADMIN_USER and E2E_ADMIN_PASSWORD to an admin of the stack');
    await login(page, ADMIN_USER!, ADMIN_PASSWORD!);
    await page.goto('/wall');
    await page.locator('article', { hasText: post }).getByRole('button', { name: 'Report' }).click();
    await page.locator('#report-dialog').getByRole('button', { name: 'Send report' }).click();
    await expect(page.locator('#report-dialog').getByRole('status')).toContainText('Meatkeeper');

    await page.goto('/admin?tab=reports');
    await page.locator('article', { hasText: post }).getByRole('button', { name: 'Hide content' }).click();
    const ask = page.locator('dialog[open]');
    await ask.getByLabel('Reason').fill('E2E: spam');
    await ask.getByRole('button', { name: 'OK' }).click();
    await expect(page.locator('article', { hasText: post })).toHaveCount(0); // the report is resolved

    const anon = await browser.newPage({ baseURL: test.info().project.use.baseURL });
    await anon.goto('/wall');
    await expect(anon.locator('h1').first()).toBeVisible();
    await expect(anon.getByText(post)).toHaveCount(0);
    await anon.close();
  });
});
