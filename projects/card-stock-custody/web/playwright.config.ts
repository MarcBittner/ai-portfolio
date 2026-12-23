import { defineConfig } from '@playwright/test'

// Needs the app running at BASE_URL (ci.sh starts it).
export default defineConfig({
  testDir: 'e2e',
  workers: 1,
  globalSetup: './e2e/fake-camera.ts',
  use: {
    baseURL: process.env.BASE_URL ?? 'http://127.0.0.1:8080',
    permissions: ['camera'],
    launchOptions: {
      args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', '--use-file-for-fake-video-capture=/tmp/card-barcode.y4m'],
    },
  },
})
