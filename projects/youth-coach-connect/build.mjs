import { build } from 'esbuild';

await build({
  entryPoints: ['web/main.tsx'],
  bundle: true,
  minify: true,
  jsx: 'automatic',
  alias: { 'react-native': 'react-native-web' },
  define: { 'process.env.NODE_ENV': '"production"', __DEV__: 'false', global: 'window' },
  outfile: 'public/app.js',
});

await build({ entryPoints: ['src/server.ts'], bundle: true, platform: 'node', format: 'esm', outfile: 'dist/server.js' });
