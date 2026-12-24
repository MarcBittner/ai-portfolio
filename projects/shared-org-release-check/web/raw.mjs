import { readFileSync } from 'node:fs';
import path from 'node:path';

/** Imports the sample metadata files as text, so they stay real .trigger and .xml files. */
export default function rawSample() {
  const root = path.resolve('sample');
  return {
    name: 'raw-sample',
    enforce: 'pre',
    resolveId(source, importer) {
      if (!importer || !source.startsWith('.')) return null;
      const file = path.resolve(path.dirname(importer.replace('\0raw:', '')), source);
      return file.startsWith(root) ? `\0raw:${file}.js` : null;
    },
    load(id) {
      if (!id.startsWith('\0raw:')) return null;
      return `export default ${JSON.stringify(readFileSync(id.slice(5, -3), 'utf8'))};`;
    },
  };
}
