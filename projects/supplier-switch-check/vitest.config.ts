import { defineConfig } from "vitest/config";

export default defineConfig({
  test: { include: ["server/test/**/*.test.ts", "web/src/**/*.test.ts"], fileParallelism: false, testTimeout: 60_000, hookTimeout: 60_000 },
});
