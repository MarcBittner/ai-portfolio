import { defineConfig } from "vitest/config";
process.env.SEEDED_DATABASE ??= `seeded_${process.pid}`;
// The slow files wait for real seconds to pass, so more of them run at once than there are cores.
export default defineConfig({ test: { globalSetup: "tests/pg.ts", include: ["tests/**/*.test.ts"], maxWorkers: 4, testTimeout: 20_000, hookTimeout: 30_000 } });
