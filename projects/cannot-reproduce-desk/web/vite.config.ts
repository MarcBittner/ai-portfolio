import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

const server = 'http://localhost:8080'
export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': server, '/assistant': server, '/health': server } },
  test: { environment: 'jsdom', testTimeout: 30000 },
})
