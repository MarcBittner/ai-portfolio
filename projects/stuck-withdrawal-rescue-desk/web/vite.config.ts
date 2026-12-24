import { defineConfig } from 'vite';

export default defineConfig({
  server: { proxy: { '/api': 'http://127.0.0.1:8080', '/openapi.yaml': 'http://127.0.0.1:8080' } },
  build: { target: 'es2022' },
});
