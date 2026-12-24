import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig(({ isSsrBuild }) => ({
  plugins: [react(), tailwindcss()],
  // The server is bundled whole, so the image carries no node_modules.
  ssr: { noExternal: true },
  build: isSsrBuild ? { target: "node22", copyPublicDir: false } : { outDir: "dist/web", emptyOutDir: true },
}));
