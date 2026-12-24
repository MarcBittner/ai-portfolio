import { copyFileSync, mkdirSync, readFileSync } from 'node:fs';
import lwc from '@lwc/rollup-plugin';
import resolve from '@rollup/plugin-node-resolve';
import replace from '@rollup/plugin-replace';
import terser from '@rollup/plugin-terser';

/** Samples are the real metadata files, bundled as text. */
const raw = {
  name: 'raw',
  async resolveId(id, from) {
    if (!id.endsWith('?raw')) return null;
    const file = await this.resolve(id.slice(0, -4), from, { skipSelf: true });
    return `\0raw:${file.id}`;
  },
  load(id) {
    return id.startsWith('\0raw:') ? `export default ${JSON.stringify(readFileSync(id.slice(5), 'utf8'))};` : null;
  },
};
const copy = {
  name: 'copy',
  writeBundle() {
    mkdirSync('dist', { recursive: true });
    for (const f of ['index.html', 'app.css']) copyFileSync(`web/${f}`, `dist/${f}`);
  },
};

export default {
  input: 'web/main.js',
  output: { file: 'dist/app.js', format: 'esm' },
  plugins: [
    raw,
    replace({ preventAssignment: true, 'process.env.NODE_ENV': JSON.stringify('production') }),
    lwc({ rootDir: 'web', modules: [{ dir: 'modules' }] }),
    resolve({ browser: true }),
    terser(),
    copy,
  ],
};
