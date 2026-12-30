import { build } from "esbuild";
import { cpSync, mkdirSync, readdirSync } from "node:fs";

const out = "src/quotedesk/static";
mkdirSync(out, { recursive: true });
await build({
  entryPoints: ["web/main.tsx"], outfile: `${out}/app.js`, bundle: true, format: "esm", platform: "browser",
  target: "es2022", minify: true, jsx: "automatic", define: { "process.env.NODE_ENV": '"production"' },
  external: ["fs", "fs/promises", "path", "url", "module", "crypto", "stream", "zlib", "util", "ws"],
});
const dist = "node_modules/@electric-sql/pglite/dist";
for (const f of readdirSync(dist)) if (/^(pglite|postgres)\.(wasm|data)$/.test(f)) cpSync(`${dist}/${f}`, `${out}/${f}`);
for (const f of ["index.html", "style.css"]) cpSync(`web/${f}`, `${out}/${f}`);
