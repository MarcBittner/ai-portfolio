import { readdirSync } from 'node:fs';
import type { Canonical } from '../match/types.js';

export interface Mapping {
  source: { id: string; name: string; format: string; idOf: (raw: unknown) => unknown };
  read: (raw: unknown) => Canonical;
}

const skip = new Set(['index', 'day']);

/** Every other file in this folder is a clinic: adding one needs no change elsewhere. */
export async function loadMappings(): Promise<Map<string, Mapping>> {
  const out = new Map<string, Mapping>();
  for (const file of readdirSync(new URL('.', import.meta.url)).sort()) {
    const m = /^(.+?)\.(ts|js)$/.exec(file);
    if (!m || file.endsWith('.d.ts') || skip.has(m[1])) continue;
    const mod: Mapping = await import(new URL(file, import.meta.url).href);
    out.set(mod.source.id, mod);
  }
  return out;
}
