import { build } from "esbuild";
import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, writeFileSync, copyFileSync } from "node:fs";

const out = process.env.OUT ?? "../public";
mkdirSync(out, { recursive: true });
await build({ entryPoints: ["src/main.tsx"], bundle: true, minify: true, outfile: `${out}/app.js`,
  define: { "process.env.NODE_ENV": '"production"' }, jsx: "automatic" });
copyFileSync("src/styles.css", `${out}/app.css`);
// The front end of a proxy keeps .js and .css for hours, so each build gets its own address.
const version = (f) => createHash("sha256").update(readFileSync(`${out}/${f}`)).digest("hex").slice(0, 10);
writeFileSync(`${out}/index.html`, readFileSync("src/index.html", "utf8")
  .replace("app.css", `app.css?v=${version("app.css")}`).replace("app.js", `app.js?v=${version("app.js")}`));
