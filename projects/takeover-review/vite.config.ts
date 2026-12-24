import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  worker: { format: "es" },
  optimizeDeps: { exclude: ["@electric-sql/pglite"] },
  build: { chunkSizeWarningLimit: 5000 },
  // Each Postgres takes several hundred megabytes, so only three run side by side.
  test: { include: ["tests/**/*.test.ts"], maxWorkers: 3, testTimeout: 60_000, hookTimeout: 60_000 },
});
