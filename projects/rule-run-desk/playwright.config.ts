import { defineConfig } from '@playwright/test';

const port = process.env.E2E_PORT ?? '4173';

export default defineConfig({
  testDir: 'e2e',
  timeout: 30000,
  workers: 1,
  retries: 0,
  reporter: [['list']],
  use: { baseURL: `http://127.0.0.1:${port}`, browserName: 'chromium' },
  webServer: {
    command: 'npm run build && node dist/server/index.cjs',
    url: `http://127.0.0.1:${port}/health`,
    timeout: 180000,
    reuseExistingServer: false,
    env: { ...(process.env as Record<string, string>), PORT: port, MONGO_DB: 'rule_run_e2e' },
  },
});
