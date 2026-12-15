import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "e2e",
  timeout: 60000,
  retries: 1,
  reporter: "list",
  use: { viewport: { width: 1280, height: 900 } },
  webServer: { command: "node dist/src/main.js", port: 4173, env: { PORT: "4173", HOST: "::" }, reuseExistingServer: false, timeout: 30000 },
});
