import { defineConfig } from '@playwright/test';
import { camera } from './camera';

// Records the tutorials against the same isolated stack as the browser suite:
//   npm run tutorials
export default defineConfig({
  testDir: '.',
  testMatch: '*.tutorial.ts',
  // One recording at a time: the videos are paced for people, not for speed.
  workers: 1,
  timeout: 900_000,
  use: {
    baseURL: 'http://127.0.0.1:4173',
    // The label scanner gets a stand-in camera: a recording of a labelled tool, written by the
    // tutorial that needs it before the scanner opens.
    launchOptions: {
      args: [
        '--use-fake-ui-for-media-stream',
        '--use-fake-device-for-media-stream',
        `--use-file-for-fake-video-capture=${camera}`,
      ],
    },
  },
  outputDir: process.env.NELSON_BROWSER_RESULTS ?? '../artifacts/browser-results',
  webServer: {
    command: 'npm run preview',
    cwd: '..',
    url: 'http://127.0.0.1:4173',
    reuseExistingServer: !process.env.CI && !process.env.NELSON_BROWSER_ISOLATED,
  },
});
