import { defineConfig } from "vite";

export default defineConfig({
  publicDir: false,
  build: {
    outDir: "dist/widget",
    emptyOutDir: false,
    lib: { entry: "src/widget.js", formats: ["iife"], name: "SpendPlanGrid", fileName: () => "spend-plan-grid.js" },
  },
});
