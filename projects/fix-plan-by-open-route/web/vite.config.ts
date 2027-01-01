import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The page is served with a policy that forbids outgoing requests, so nothing is fetched at run time.
export default defineConfig({ plugins: [react()], build: { modulePreload: { polyfill: false }, assetsInlineLimit: 0 } });
