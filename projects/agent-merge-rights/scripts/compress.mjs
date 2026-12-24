import { cpSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { gzipSync } from "node:zlib";

const root = new URL("../dist/web", import.meta.url).pathname;
for (const name of ["cli.mjs", "run-worker.mjs"]) cpSync(join(root, "..", name), join(root, "tool", name));
for (const name of readdirSync(root, { recursive: true })) {
  if (/\.(m?js|css|html|json|svg)$/.test(name)) writeFileSync(join(root, `${name}.gz`), gzipSync(readFileSync(join(root, name)), { level: 9 }));
}
