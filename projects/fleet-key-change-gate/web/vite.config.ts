import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const app = "http://localhost:8080";

export default defineConfig({
  plugins: [react()],
  server: { proxy: Object.fromEntries(["/api", "/plans", "/files", "/record"].map((p) => [p, app])) },
});
