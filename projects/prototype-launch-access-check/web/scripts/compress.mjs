// The server sends these copies as they are, so a small machine does not compress 10 MB of wasm per visitor.
import { readdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { brotliCompressSync, constants, gzipSync } from "node:zlib";

const walk = (dir) => readdirSync(dir).flatMap((f) => (statSync(join(dir, f)).isDirectory() ? walk(join(dir, f)) : [join(dir, f)]));
for (const f of walk("dist")) {
  const raw = readFileSync(f);
  if (raw.length < 1024 || /\.(br|gz)$/.test(f)) continue;
  writeFileSync(`${f}.br`, brotliCompressSync(raw, { params: { [constants.BROTLI_PARAM_QUALITY]: 9, [constants.BROTLI_PARAM_SIZE_HINT]: raw.length } }));
  writeFileSync(`${f}.gz`, gzipSync(raw, { level: 9 }));
}
