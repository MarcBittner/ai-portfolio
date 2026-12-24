// Compresses the built files once, so that the small server never has to.
import fs from "node:fs";
import path from "node:path";
import { gzipSync } from "node:zlib";

for (const entry of fs.readdirSync("dist", { recursive: true, withFileTypes: true })) {
  const file = path.join(entry.parentPath, entry.name);
  if (entry.isFile() && /\.(html|js|css|json|wasm|data)$/.test(file)) fs.writeFileSync(`${file}.zipped`, gzipSync(fs.readFileSync(file), { level: 9 }));
}
