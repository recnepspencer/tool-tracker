import { defineConfig } from '@playwright/test';

// Records the tutorials against the same isolated stack as the browser suite:
//   npm run tutorials
export default defineConfig({
  testDir: '.',
  testMatch: '*.tutorial.ts',
  // One recording at a time: the videos are paced for people, not for speed.
  workers: 1,
  timeout: 900_000,
  use: { baseURL: 'http://127.0.0.1:4173' },
  outputDir: process.env.NELSON_BROWSER_RESULTS ?? '../artifacts/browser-results',
  webServer: {
    command: 'npm run preview',
    cwd: '..',
    url: 'http://127.0.0.1:4173',
    reuseExistingServer: !process.env.CI && !process.env.NELSON_BROWSER_ISOLATED,
  },
});
