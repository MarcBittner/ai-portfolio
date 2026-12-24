import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig(({ isSsrBuild }) => ({
  plugins: [react(), tailwindcss()],
  build: isSsrBuild
    ? { target: "node22", copyPublicDir: false }
    : { outDir: "dist/web", emptyOutDir: true, rollupOptions: { input: ["index.html", "embed.html"] } },
}));
