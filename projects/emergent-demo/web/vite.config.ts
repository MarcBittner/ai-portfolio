import react from "@vitejs/plugin-react";
import { resolve } from "node:path";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  build: {
    outDir: "../dist/web",
    emptyOutDir: true,
    manifest: true,
    rollupOptions: { input: { index: resolve(__dirname, "index.html"), preview: resolve(__dirname, "preview.html") } },
  },
});
