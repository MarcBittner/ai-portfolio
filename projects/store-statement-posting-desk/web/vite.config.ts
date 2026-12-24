import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  build: { outDir: process.env.OUT_DIR ?? "dist", emptyOutDir: true },
  server: { proxy: { "/api": "http://localhost:8080" } },
});
