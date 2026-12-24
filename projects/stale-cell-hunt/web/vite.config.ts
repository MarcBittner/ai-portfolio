import { defineConfig } from "vitest/config";

export default defineConfig({
  base: "/static/",
  build: { outDir: "../src/stalecell/static", emptyOutDir: true, target: "es2022", assetsInlineLimit: 0 },
  worker: { format: "es" },
  test: { testTimeout: 60000 },
});
