import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

export default defineConfig({
  root: 'web',
  plugins: [react()],
  resolve: { alias: { 'react-native': 'react-native-web' } },
  define: { __DEV__: 'false', global: 'window' },
  build: { outDir: '../dist/web', emptyOutDir: true },
});
