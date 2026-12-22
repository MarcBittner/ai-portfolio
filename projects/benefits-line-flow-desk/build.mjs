import { build } from 'esbuild';

await build({
  entryPoints: ['web/main.tsx'],
  bundle: true,
  minify: true,
  jsx: 'automatic',
  define: { 'process.env.NODE_ENV': '"production"' },
  outfile: 'public/app.js',
});

await build({ entryPoints: ['src/server.ts'], bundle: true, platform: 'node', format: 'esm', outfile: 'dist/server.js' });
