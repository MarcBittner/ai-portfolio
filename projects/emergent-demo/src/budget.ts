import { gzipSync } from "node:zlib";
import { readFileSync } from "node:fs";
import { join } from "node:path";

export const JS_BUDGET_BYTES = 200 * 1024;

interface ManifestChunk {
  file: string;
  isEntry?: boolean;
  imports?: string[];
}
export type Manifest = Record<string, ManifestChunk>;

export function initialJsGzipBytes(distWeb: string, manifest: Manifest, entry = "index.html"): number {
  const seen = new Set<string>();
  const visit = (key: string): number => {
    const chunk = manifest[key];
    if (!chunk || seen.has(key)) return 0;
    seen.add(key);
    const own = chunk.file.endsWith(".js") ? gzipSync(readFileSync(join(distWeb, chunk.file))).length : 0;
    return own + (chunk.imports ?? []).reduce((n, k) => n + visit(k), 0);
  };
  return visit(entry);
}

export function readManifest(distWeb: string): Manifest {
  return JSON.parse(readFileSync(join(distWeb, ".vite", "manifest.json"), "utf8")) as Manifest;
}
