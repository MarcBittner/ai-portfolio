import { build } from "esbuild";
import { copyFileSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";

mkdirSync("public", { recursive: true });
await build({
  entryPoints: ["web/app.tsx"],
  bundle: true,
  minify: true,
  format: "iife",
  jsx: "automatic",
  target: "es2020",
  outfile: "public/app.js",
  define: { "process.env.NODE_ENV": '"production"' },
});
const v = Date.now();
writeFileSync("public/index.html", readFileSync("web/index.html", "utf8").replace("/app.js", `/app.js?v=${v}`).replace("/style.css", `/style.css?v=${v}`));
copyFileSync("web/style.css", "public/style.css");
