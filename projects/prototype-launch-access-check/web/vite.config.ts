import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  // PGlite finds its wasm next to its own module, which pre-bundling would move.
  optimizeDeps: { exclude: ["@electric-sql/pglite"] },
  worker: { format: "es" },
  build: { target: "es2022" },
  test: { testTimeout: 60000, hookTimeout: 60000 },
});
