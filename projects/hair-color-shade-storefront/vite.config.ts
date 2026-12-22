import vue from "@vitejs/plugin-vue";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [vue()],
  test: { include: ["test/**/*.test.ts"], testTimeout: 60000, hookTimeout: 60000 },
});
