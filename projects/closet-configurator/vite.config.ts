import { defineConfig } from "vite";

export default defineConfig({
  root: "web",
  esbuild: { jsx: "automatic" },
  build: { outDir: "../dist", emptyOutDir: true, chunkSizeWarningLimit: 900 },
  server: { proxy: { "/api": "http://localhost:8080" } },
});
