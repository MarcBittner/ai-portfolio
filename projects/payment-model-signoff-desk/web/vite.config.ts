import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

export default defineConfig({
  plugins: [react()],
  build: { assetsInlineLimit: 0, chunkSizeWarningLimit: 1200 },
  server: { proxy: { '/graphql': 'http://localhost:8080' } },
  test: { environment: 'jsdom', testTimeout: 30000, hookTimeout: 60000 },
});
