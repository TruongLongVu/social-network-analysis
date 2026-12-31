const { defineConfig, devices } = require('@playwright/test');

module.exports = defineConfig({
  testDir: './e2e',
  testMatch: '**/*.spec.js',
  fullyParallel: false,
  workers: 1,
  timeout: 90_000,
  expect: { timeout: 10_000 },
  reporter: 'line',
  use: {
    baseURL: process.env.PLAYWRIGHT_BASE_URL || 'http://127.0.0.1:5000',
    browserName: 'chromium',
    headless: true,
    launchOptions: {
      slowMo: Number(process.env.PLAYWRIGHT_SLOW_MO || 0),
    },
    trace: 'retain-on-failure',
    ...devices['Desktop Chrome'],
  },
});
