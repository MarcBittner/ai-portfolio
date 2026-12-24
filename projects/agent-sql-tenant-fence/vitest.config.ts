import { defineConfig } from "vitest/config";

// The files share one database, and each one rebuilds it.
export default defineConfig({ test: { include: ["test/**/*.test.ts"], fileParallelism: false, testTimeout: 30_000, hookTimeout: 60_000 } });
