import lwc from '@lwc/rollup-plugin';
import resolve from '@rollup/plugin-node-resolve';
import replace from '@rollup/plugin-replace';

export default {
  input: 'src/main.js',
  output: { file: 'public/app.js', format: 'esm' },
  plugins: [
    replace({ preventAssignment: true, 'process.env.NODE_ENV': JSON.stringify('production') }),
    lwc({ rootDir: 'src', modules: [{ dir: 'modules' }] }),
    resolve(),
  ],
};
