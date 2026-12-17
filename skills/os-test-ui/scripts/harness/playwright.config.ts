import path from 'node:path';

import { defineConfig } from '@playwright/test';

const runDir = process.env.RUN_DIR;
if (runDir === undefined) {
  throw new Error('RUN_DIR is not set. Run the harness through SKILL.md step 8, never bare.');
}
const label = process.env.OS_TEST_UI_LABEL ?? 'run';

export default defineConfig({
  testDir: path.join(runDir, 'specs'),
  outputDir: path.join(runDir, 'test-results', label),
  // `next dev` compiles each route on first visit, so the first navigation can take a minute.
  timeout: 180_000,
  expect: { timeout: 30_000 },
  retries: 0, // a retry hides a flaky run; the auditor wants every attempt
  workers: 1,
  fullyParallel: false, // pragma: allowlist secret
  reporter: [['list'], ['json', { outputFile: path.join(runDir, 'results', `${label}.json`) }]],
  use: {
    viewport: { width: 1440, height: 900 },
    ignoreHTTPSErrors: true, // pragma: allowlist secret
    actionTimeout: 15_000,
    navigationTimeout: 90_000,
    trace: 'on',
    // Full viewport size: Playwright's default scales the recording down to fit 800 px, which makes text unreadable.
    video: { mode: 'on', size: { width: 1440, height: 900 } },
    screenshot: 'only-on-failure',
  },
  projects: [
    { name: 'pr', use: { baseURL: process.env.PR_URL } },
    { name: 'base', use: { baseURL: process.env.BASE_URL } },
  ],
});
