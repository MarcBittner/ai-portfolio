import vue from "@vitejs/plugin-vue";
import { defineConfig } from "vitest/config";

export default defineConfig({
  root: "web",
  plugins: [vue()],
  build: { outDir: "../dist", emptyOutDir: true },
  server: { proxy: { "/api": "http://localhost:8080" } },
  // The database tests share one server, so files run one after another.
  test: { root: ".", include: ["test/*.test.ts"], fileParallelism: false },
});
