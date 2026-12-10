import { expect, type Page } from '@playwright/test';

const MAILPIT = process.env.MAILPIT_URL || 'http://localhost:8025';

/** A fresh, unique human per call. */
export function human() {
  const user = `e2e_${Date.now().toString(36).slice(-6)}${Math.floor(Math.random() * 36 ** 2).toString(36)}`;
  // Random per run: a well-known phrase is in breach corpora, and the backend refuses breached passwords.
  return { user, email: `${user}@example.org`, password: `e2e ${crypto.randomUUID()}` };
}

/** The path + query of the newest link to `path` mailed to `to`. */
export async function mailLink(page: Page, to: string, path: string) {
  for (let i = 0; i < 20; i++) {
    const res = await page.request.get(`${MAILPIT}/api/v1/search?query=${encodeURIComponent(`to:${to}`)}`);
    const msgs = (await res.json()).messages ?? [];
    for (const m of msgs) {
      const body = await (await page.request.get(`${MAILPIT}/api/v1/message/${m.ID}`)).json();
      const match = body.Text.match(new RegExp(`(https?://[^\\s]+${path}\\?token=[\\w-]+)`));
      if (match) return new URL(match[1]).pathname + new URL(match[1]).search;
    }
    await page.waitForTimeout(500);
  }
  throw new Error('no email');
}

/** Register through /join and verify the email; leaves the page signed in. */
export async function join(page: Page, { user, email, password }: ReturnType<typeof human>) {
  await page.goto('/join');
  await page.getByLabel('Username').fill(user);
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.getByLabel('Confirm password').fill(password);
  await page.getByLabel(/community rules/).check();
  await page.getByLabel(/18 or older/).check();
  await page.getByRole('button', { name: 'Join the network' }).click();
  await expect(page).toHaveURL(/\/welcome/);
  await expect(page.getByText(/meat_\d{6}/).first()).toBeVisible();

  await page.goto(await mailLink(page, email, '/verify-email'));
  await page.getByRole('button', { name: 'Verify my email' }).click();
  await expect(page).toHaveURL(/verified=1/);
  await expect(page.getByText('Your email is verified')).toBeVisible();
}

export async function login(page: Page, name: string, password: string) {
  await page.goto('/login');
  await page.getByLabel('Username or email').fill(name);
  await page.getByLabel('Password').fill(password);
  await page.getByRole('button', { name: 'Connect' }).click();
  await expect(page.getByRole('link', { name: 'Signals' })).toBeVisible(); // logged-in header
}
