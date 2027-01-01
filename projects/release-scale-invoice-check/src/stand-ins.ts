/** Opens the stand-in firms that build-data wrote, read only. */
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { DatabaseSync } from 'node:sqlite';
import type { Counts } from './firms.js';

export const counts = (JSON.parse(readFileSync(new URL('../data/firm-counts.json', import.meta.url), 'utf8')) as { firms: Counts[] }).firms;
export const openStandIns = (dir: string) => counts.map((_, i) => new DatabaseSync(join(dir, `${i}.db`), { readOnly: true }));
