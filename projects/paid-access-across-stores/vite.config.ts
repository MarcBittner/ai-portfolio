import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  root: "src/web",
  plugins: [react()],
  resolve: { alias: { "react-native": "react-native-web" } },
  build: { outDir: "../../dist/web", emptyOutDir: true },
  test: { root: "." },
} as Parameters<typeof defineConfig>[0]);
