import { defineConfig, devices } from '@playwright/test';

const PORT = Number(process.env.E2E_PORT ?? 4322);
// Tests use relative paths, so the same suite runs against a build with BASE_PATH=/haas.
const BASE = (process.env.BASE_PATH ?? '/').replace(/\/$/, '');

export default defineConfig({
  testDir: 'tests/e2e',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? 'github' : 'list',
  use: { baseURL: `http://127.0.0.1:${PORT}${BASE}/`, trace: 'retain-on-failure' },
  projects: [
    { name: 'desktop', use: { ...devices['Desktop Chrome'] }, grepInvert: /@mobile/ },
    { name: 'mobile', use: { ...devices['Pixel 7'] }, grep: /@mobile/ },
  ],
  webServer: {
    // Runs the production build, like the Docker image does.
    command: 'node ./server.mjs',
    url: `http://127.0.0.1:${PORT}${BASE}/api/v1/health`,
    env: { HOST: '127.0.0.1', PORT: String(PORT) },
    reuseExistingServer: !process.env.CI,
    timeout: 30_000,
  },
});
