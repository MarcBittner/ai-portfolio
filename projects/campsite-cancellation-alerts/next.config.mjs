const alias = { 'react-native': 'react-native-web' };

export default {
  output: 'standalone',
  turbopack: {
    root: import.meta.dirname,
    resolveAlias: alias,
    resolveExtensions: ['.web.tsx', '.web.ts', '.tsx', '.ts', '.jsx', '.js', '.json'],
  },
  async headers() {
    return [{ source: '/api/:path*', headers: [{ key: 'Cache-Control', value: 'private, no-store' }] }];
  },
};
