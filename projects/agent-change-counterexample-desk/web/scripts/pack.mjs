import { readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { promisify } from "node:util";
import { brotliCompress, constants, gzip } from "node:zlib";

// Packed once at build time: packing 18 MB for each visitor would keep a small server busy.
const root = process.argv[2] ?? "out";
await Promise.all(readdirSync(root, { recursive: true, withFileTypes: true })
  .filter((f) => f.isFile() && /\.(html|js|css|json|wasm|svg|txt)$/.test(f.name))
  .map(async (f) => {
    const path = join(f.parentPath, f.name);
    const data = readFileSync(path);
    const [br, gz] = await Promise.all([
      promisify(brotliCompress)(data, { params: { [constants.BROTLI_PARAM_QUALITY]: 9, [constants.BROTLI_PARAM_LGWIN]: 22 } }),
      promisify(gzip)(data, { level: 9 }),
    ]);
    writeFileSync(`${path}.br`, br);
    writeFileSync(`${path}.gz`, gz);
  }));
