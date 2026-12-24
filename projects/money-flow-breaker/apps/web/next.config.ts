import { fileURLToPath } from 'node:url';
import type { NextConfig } from 'next';

const root = fileURLToPath(new URL('../..', import.meta.url));
/** Fixed at build time. The API listens on this machine only, and /api and /health are all that is passed on. */
const api = 'http://127.0.0.1:4000';

const config: NextConfig = {
  output: 'standalone',
  outputFileTracingRoot: root,
  turbopack: { root },
  poweredByHeader: false,
  devIndicators: false,
  rewrites: async () => [
    { source: '/api/:path*', destination: `${api}/api/:path*` },
    { source: '/health', destination: `${api}/health` },
  ],
};
export default config;
