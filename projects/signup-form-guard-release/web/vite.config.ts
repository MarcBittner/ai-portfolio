import vue from "@vitejs/plugin-vue";
import { defineConfig } from "vite";

// The page is written as app.html, so that / goes through Laravel and is never cached.
export default defineConfig({
  plugins: [vue()],
  build: { outDir: "../public", emptyOutDir: false, assetsDir: "assets", rollupOptions: { input: "app.html" } },
});
