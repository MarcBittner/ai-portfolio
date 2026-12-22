import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

export default defineConfig({
  base: '/app/',
  plugins: [vue()],
  build: { outDir: '../public/app', emptyOutDir: true },
  server: { proxy: { '/api': 'http://localhost:8080' } },
})
