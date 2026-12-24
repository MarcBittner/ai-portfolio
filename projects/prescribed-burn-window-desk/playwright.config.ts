import { defineConfig } from "@playwright/test";

const port = Number(process.env.E2E_PORT ?? 8317);
export default defineConfig({
  testDir: "e2e",
  timeout: 60_000,
  use: { baseURL: `http://127.0.0.1:${port}` },
  webServer: { command: "node dist/server/index.cjs", url: `http://127.0.0.1:${port}/health`, env: { PORT: String(port) }, reuseExistingServer: false },
});
