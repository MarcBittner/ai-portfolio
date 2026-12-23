/** @type {import('next').NextConfig} */
export default {
  output: 'standalone',
  poweredByHeader: false,
  // The public address is forwarded to the app under a different Host header.
  experimental: { serverActions: { allowedOrigins: ['*.tanglement.dev', '*.onrender.com'] } },
};
