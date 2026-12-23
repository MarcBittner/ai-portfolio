import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  root: "src/web",
  resolve: { alias: { "react-native": "react-native-web" } },
  test: { root: ".", include: ["tests/**/*.test.ts"] },
  build: { outDir: "../../dist/web", emptyOutDir: true },
});
