import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  // Committed, so the image needs no Node stage.
  build: { outDir: "../src/countypeak/static", emptyOutDir: true },
  server: { proxy: { "/api": "http://localhost:8080", "/atlas.json": "http://localhost:8080" } },
});
