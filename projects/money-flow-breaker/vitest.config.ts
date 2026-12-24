import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vitest/config';

const src = (path: string) => fileURLToPath(new URL(path, import.meta.url));

export default defineConfig({
  resolve: {
    alias: [
      { find: 'money-flow-breaker/compare', replacement: src('packages/breaker/src/compare.ts') },
      { find: 'money-flow-breaker/mcp', replacement: src('packages/breaker/src/mcp.ts') },
      { find: 'money-flow-breaker', replacement: src('packages/breaker/src/index.ts') },
      { find: 'gift-flow', replacement: src('packages/flows/src/index.ts') },
    ],
  },
  test: {
    // The counts a run measures belong in the CI log, also when it passes.
    silent: false,
    disableConsoleIntercept: true,

    include: ['tests/**/*.test.ts'],
    globalSetup: ['tests/setup.ts'],
    testTimeout: 60_000,
    hookTimeout: 60_000,
  },
});
