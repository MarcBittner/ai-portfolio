/** Makes the 12 stand-in firms from their counts, one SQLite file each, while the image is built. */
import { mkdirSync, readFileSync, rmSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { firmDb } from './data.js';
import { standIn, type Counts } from './firms.js';

const dir = process.argv[2] ?? 'firms';
rmSync(dir, { recursive: true, force: true });
mkdirSync(dir, { recursive: true });
const { firms } = JSON.parse(readFileSync(new URL('../data/firm-counts.json', import.meta.url), 'utf8')) as { firms: Counts[] };
let bytes = 0;
firms.forEach((c, i) => {
  const path = join(dir, `${i}.db`);
  firmDb(standIn(c, i), path).close();
  bytes += statSync(path).size;
});
console.log(`12 firms in ${dir}: ${(bytes / 1e6).toFixed(0)} MB`);
