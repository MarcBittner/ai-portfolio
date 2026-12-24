import lwc from '@lwc/rollup-plugin';
import resolve from '@rollup/plugin-node-resolve';
import replace from '@rollup/plugin-replace';
import { copyFileSync, existsSync } from 'node:fs';
import path from 'node:path';
import esbuild, { minify } from 'rollup-plugin-esbuild';
import rawSample from './raw.mjs';

export default {
  input: 'src/main.js',
  output: { file: 'dist/main.js', format: 'iife' },
  plugins: [
    rawSample(),
    {
      // The LWC plugin assumes .js for relative imports; the engine is TypeScript.
      name: 'engine-ts',
      resolveId(source, importer) {
        if (!importer || !source.startsWith('.')) return null;
        const file = `${path.resolve(path.dirname(importer), source)}.ts`;
        return existsSync(file) ? file : null;
      },
    },
    replace({ 'process.env.NODE_ENV': JSON.stringify('production'), preventAssignment: true }),
    lwc({ rootDir: 'src/modules', exclude: ['src/engine/**', 'sample/**'] }),
    resolve({ extensions: ['.js', '.ts'] }),
    esbuild({ include: /\.ts$/, target: 'es2022' }),
    minify({ target: 'es2022' }),
    { name: 'page', writeBundle: () => copyFileSync('src/index.html', 'dist/index.html') },
  ],
  onwarn(warning, warn) {
    throw new Error(warning.message ?? warn(warning));
  },
};
