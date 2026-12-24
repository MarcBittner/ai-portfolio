import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The preload helper fetches files itself, which the server's policy forbids on purpose.
export default defineConfig({ plugins: [react()], build: { modulePreload: { polyfill: false } } });
