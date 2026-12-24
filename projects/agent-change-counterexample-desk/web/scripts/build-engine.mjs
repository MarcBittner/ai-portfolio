import { createHash } from "node:crypto";
import { copyFileSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import { phpFiles } from "./php-files.mjs";

const at = (path) => fileURLToPath(new URL(`../${path}`, import.meta.url));
const loader = at("node_modules/@php-wasm/web-8-3/asyncify/php_8_3.js");
const wasm = at("node_modules/@php-wasm/web-8-3/asyncify/8_3_33/php_8_3.wasm");
const out = at("public/engine");
const hash = (data) => createHash("sha256").update(data).digest("hex").slice(0, 12);

rmSync(out, { recursive: true, force: true });
mkdirSync(out, { recursive: true });
const wasmBytes = readFileSync(wasm);
const wasmFile = `/engine/php-${hash(wasmBytes)}.wasm`;
copyFileSync(wasm, `${out}/${wasmFile.split("/").pop()}`);
const files = JSON.stringify(phpFiles());
const filesFile = `/engine/files-${hash(files)}.json`;
writeFileSync(`${out}/${filesFile.split("/").pop()}`, files);

await build({
  entryPoints: [at("engine/worker.ts")],
  outfile: `${out}/worker.js`,
  bundle: true,
  minify: true,
  format: "iife",
  target: "es2022",
  // The package has no public path to the one build that runs in every browser, so the file is named here.
  alias: { "php-loader": loader },
  loader: { ".wasm": "empty" },
  external: ["fs", "path", "ws", "crypto", "events", "worker_threads", "node:*"],
  define: {
    WASM_FILE: JSON.stringify(wasmFile),
    WASM_SIZE: String(wasmBytes.length),
    PHP_FILES: JSON.stringify(filesFile),
  },
  logLevel: "warning",
});
