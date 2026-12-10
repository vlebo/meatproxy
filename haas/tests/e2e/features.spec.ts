import { expect, test } from '@playwright/test';

const BASE = (process.env.BASE_PATH ?? '/').replace(/\/$/, '');

test.describe('instance catalog', () => {
  test('filters, searches and sorts', async ({ page }) => {
    await page.goto('./instances');
    const rows = page.getByTestId('catalog-row');
    await expect(rows).toHaveCount(12);
    await page.getByTestId('catalog-family').selectOption('management');
    await expect(rows).toHaveCount(3);
    await expect(page).toHaveURL(/family=management/);
    await page.getByTestId('catalog-family').selectOption('all');
    await page.getByTestId('catalog-search').fill('librarian');
    await expect(rows).toHaveCount(1);
    await expect(rows.first()).toContainText('h3.memory');
    await page.getByTestId('catalog-search').fill('');
    await page.getByTestId('catalog-sort').selectOption('price-desc');
    await expect(rows.first()).toContainText('h5.consultant');
  });

  test('detail page shows specs and links to provisioning', async ({ page }) => {
    await page.goto('./instances/h5.executive');
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Executive');
    await expect(page.getByText('SynergyOS Enterprise Edition').first()).toBeVisible();
    await expect(page.getByText('Generates additional meetings when under load.')).toBeVisible();
    await expect(page.getByRole('link', { name: 'Provision h5.executive' })).toHaveAttribute(
      'href',
      BASE + '/console?type=h5.executive#provision',
    );
  });
});

test.describe('pricing calculator', () => {
  test('updates totals and warnings', async ({ page }) => {
    await page.goto('./pricing#calculator');
    const total = page.getByTestId('calc-total');
    await expect(total).toBeVisible();
    const before = await total.textContent();
    await page.getByTestId('calc-replicas').fill('10');
    await page.getByTestId('calc-replicas').blur();
    await expect(total).not.toHaveText(before!);
    await page.getByTestId('calc-instance').selectOption('h2.standard');
    await page.getByTestId('calc-replicas').fill('1');
    await page.getByTestId('calc-hours').fill('8');
    await page.getByTestId('calc-days').fill('20');
    await page.getByTestId('calc-model').selectOption('on-demand');
    await page.getByTestId('calc-region').selectOption('eu-west-pub-1');
    await page.getByTestId('calc-plan').selectOption('free-range');
    await page.getByTestId('calc-addon-caffeine').uncheck();
    await expect(page.getByTestId('calc-compute')).toHaveText('$3,998.40');
    await page.getByTestId('calc-hours').fill('17');
    await expect(page.getByTestId('calc-warnings')).toContainText('Your infrastructure has contacted HR.');
    await page.getByTestId('calc-reset').click();
    await expect(page.getByTestId('calc-hours')).toHaveValue('8');
  });

  test('clamps invalid numbers', async ({ page }) => {
    await page.goto('./pricing#calculator');
    await page.getByTestId('calc-days').fill('400');
    await page.getByTestId('calc-days').blur();
    await expect(page.getByTestId('calc-days')).toHaveValue('31');
  });
});

test.describe('console', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('./console');
    await page.evaluate(() => localStorage.clear());
  });

  test('provisions an instance, operates it and survives a reload', async ({ page }) => {
    await page.goto('./console?type=h3.devops#provision');
    await expect(page.getByTestId('pv-type')).toHaveValue('h3.devops');
    await page.getByTestId('sim-toggle').click(); // pause: make the test deterministic
    await page.getByTestId('pv-name').fill('e2e-human');
    await page.getByTestId('pv-submit').click();
    await expect(page.getByTestId('pv-log')).toContainText('Instance provisioned.', { timeout: 10_000 });
    const row = page.getByTestId('instance-row').filter({ hasText: 'e2e-human' });
    await expect(row).toBeVisible();
    await expect(page.getByTestId('detail-status')).toContainText('Provisioning');

    await page.getByTestId('sim-step').click();
    await page.getByTestId('sim-step').click();
    await expect(page.getByTestId('detail-status')).toContainText('Running');

    await page.getByTestId('action-sleep').click();
    await expect(page.getByTestId('detail-status')).toContainText('Sleeping');
    await page.getByTestId('action-wake').click();
    await expect(page.getByTestId('detail-status')).toContainText('Running');
    await page.getByTestId('action-meeting').click();
    await expect(page.getByTestId('detail-status')).toContainText('In a meeting');

    await page.reload();
    await page.getByTestId('tab-instances').click();
    await expect(page.getByTestId('instance-row').filter({ hasText: 'e2e-human' })).toBeVisible();
    await page.getByTestId('tab-activity').click();
    await expect(page.getByTestId('activity-log')).toContainText('calendar invitation detected');
  });

  test('refuses to provision on the moon', async ({ page }) => {
    await page.goto('./console#provision');
    await page.getByTestId('pv-region').selectOption('moon-1');
    await page.getByTestId('pv-submit').click();
    await expect(page.getByRole('alert')).toContainText('No breathable atmosphere', { timeout: 10_000 });
  });

  test('creates a cluster', async ({ page }) => {
    await page.getByTestId('tab-clusters').click();
    await page.getByTestId('cl-name').fill('three-daves');
    await page.getByTestId('cl-desired').fill('3');
    await page.getByTestId('cl-submit').click();
    const card = page.getByTestId('cluster-card').filter({ hasText: 'three-daves' });
    await expect(card).toBeVisible();
    await expect(card.getByTestId('cluster-replicas')).toHaveText('3/3');
  });

  test('loads the demo environment and the overview reflects it', async ({ page }) => {
    await page.getByTestId('sim-demo').click();
    await expect(page.getByTestId('tile-total')).not.toHaveText('0');
  });

  test('console terminal shares state', async ({ page }) => {
    await page.getByTestId('tab-terminal').click();
    const input = page.getByTestId('terminal-input');
    await input.fill('meatctl instances provision h2.caffeine');
    await input.press('Enter');
    await expect(page.getByTestId('terminal')).toContainText('Human provisioned successfully');
    await page.getByTestId('tab-instances').click();
    await expect(page.getByTestId('instance-row').filter({ hasText: 'h2.caffeine' })).toBeVisible();
  });
});

test.describe('terminal', () => {
  test('runs commands, easter eggs and history', async ({ page }) => {
    await page.goto('./terminal');
    const input = page.getByTestId('terminal-input');
    const term = page.getByTestId('terminal');
    for (const [cmd, out] of [
      ['help', 'instances provision'],
      ['sudo', 'Permission denied. Please contact your manager.'],
      ['kubectl get humans', 'humanity is not a Kubernetes resource (yet).'],
      ['exit', 'There is no escape from enterprise infrastructure.'],
    ]) {
      await input.fill(cmd!);
      await input.press('Enter');
      await expect(term).toContainText(out!);
    }
    await input.press('ArrowUp');
    await expect(input).toHaveValue('exit');
    await input.fill('clear');
    await input.press('Enter');
    await expect(term).not.toContainText('Permission denied');
  });
});

test.describe('benchmarks and careers', () => {
  test('leaderboard sorts and filters', async ({ page }) => {
    await page.goto('./benchmarks');
    await page.getByTestId('bench-sort').selectOption('grass');
    await expect(page).toHaveURL(/sort=grass/);
    await expect(page.getByTestId('bench-row').first()).not.toContainText('Generic LLM');
    await page.getByTestId('cat-jar').uncheck();
    await expect(page).toHaveURL(/cats=/);
  });

  test('careers questionnaire generates a report', async ({ page }) => {
    await page.goto('./careers');
    await page.getByTestId('apply').click();
    await page.getByTestId('quiz-caffeine').selectOption('Critical');
    await page.getByTestId('quiz-submit').click();
    await expect(page.getByTestId('quiz-report')).toContainText('BIOLOGICAL COMPATIBILITY REPORT');
    await expect(page.getByTestId('quiz-report')).toContainText('Caffeine dependency:      Critical');
  });

  test('API playground sends a request', async ({ page }) => {
    await page.goto('./playground');
    await page.getByRole('button', { name: /Provision a human/ }).click();
    await page.getByTestId('pg-send').click();
    await expect(page.getByTestId('pg-status')).toHaveText(/^201/);
  });
});

test.describe('docs search', () => {
  // Pagefind runs WebAssembly, so the production CSP for /haas must allow 'wasm-unsafe-eval' (set at the edge, in the
  // hosting repo's Caddyfile). This server sends no CSP: it checks that search works and that no CSP error appears.
  test('returns results without CSP errors', async ({ page }) => {
    const cspErrors: string[] = [];
    page.on('console', (m) => {
      if (/Content Security Policy|WebAssembly/i.test(m.text())) cspErrors.push(m.text());
    });
    await page.goto('./docs/');
    await page.getByRole('button', { name: 'Search' }).first().click();
    await page.getByRole('dialog', { name: 'Search' }).getByRole('textbox').fill('pricing');
    await expect(page.locator('.pagefind-ui__result').first()).toBeVisible();
    expect(cspErrors).toEqual([]);
  });
});
