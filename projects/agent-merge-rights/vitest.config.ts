import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    include: ["tests/**/*.test.ts", "sample/src/**/*.test.ts"],
    globalSetup: ["scripts/bundle.mjs"],
    testTimeout: 60_000,
  },
});
