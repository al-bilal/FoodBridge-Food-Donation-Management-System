import { defineConfig, devices } from '@playwright/test';

// The tests run against the production build served by the real Python backend,
// with a fresh in-memory demo store.
const python =
  process.env.FOODBRIDGE_PYTHON ??
  (process.platform === 'win32' ? '..\\.venv\\Scripts\\python.exe' : '../.venv/bin/python');
const port = 8765;

export default defineConfig({
  testDir: './e2e',
  workers: 1,
  fullyParallel: false,
  reporter: [['list']],
  timeout: 60_000,
  use: {
    ...devices['Desktop Chrome'],
    baseURL: `http://127.0.0.1:${port}`,
    trace: 'retain-on-failure',
  },
  webServer: {
    command: `npm run build && ${python} -m foodbridge serve --port ${port}`,
    url: `http://127.0.0.1:${port}/api/health`,
    reuseExistingServer: false,
    timeout: 180_000,
    env: {
      FOODBRIDGE_ENV: 'development',
      FOODBRIDGE_STORAGE: 'memory',
      FOODBRIDGE_DEMO_MODE: 'true',
      FOODBRIDGE_PASSWORD_ITERATIONS: '100000',
    },
  },
});
