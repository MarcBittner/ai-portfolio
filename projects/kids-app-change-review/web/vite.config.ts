import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  build: { outDir: '../public', emptyOutDir: false },
  server: { proxy: { '/api': 'http://localhost:8080' } },
})
