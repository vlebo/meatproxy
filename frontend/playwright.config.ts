import { defineConfig, devices } from '@playwright/test';

// Registration is rate limited to 5/hour/IP (stored in Postgres). Between repeated local runs:
//   docker compose -f infrastructure/compose.dev.yml exec postgres psql -U meatproxy -c "delete from rate_limit_hits"
// Requires the dev stack (backend + postgres + mailpit + astro). Start it with `make -C infrastructure dev`.
export default defineConfig({
  testDir: 'tests/e2e',
  timeout: 60_000,
  fullyParallel: false,
  workers: 1,
  use: { baseURL: process.env.E2E_BASE_URL || 'http://localhost:4321', trace: 'retain-on-failure' },
  projects: [
    { name: 'desktop', use: { ...devices['Desktop Chrome'] }, grepInvert: /@mobile/ },
    { name: 'mobile', use: { ...devices['Pixel 7'] }, grep: /@mobile/ },
  ],
});
