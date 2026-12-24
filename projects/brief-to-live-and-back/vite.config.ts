import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig(({ isSsrBuild }) => ({
  plugins: [react()],
  // The server is one file with its libraries inside, so the image carries no node_modules.
  ssr: { noExternal: true },
  build: isSsrBuild ? { target: "node22", copyPublicDir: false } : { outDir: "dist/client", assetsInlineLimit: 0 },
  server: { proxy: { "/api": "http://localhost:8080", "/p/": "http://localhost:8080", "/page.css": "http://localhost:8080" } },
}));
