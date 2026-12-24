import { defineConfig } from "vitest/config";

export default defineConfig({
  resolve: { alias: { "@": import.meta.dirname } },
  test: { fileParallelism: false, testTimeout: 20000, hookTimeout: 30000 },
});
