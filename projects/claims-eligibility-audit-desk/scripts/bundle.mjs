import { build } from "esbuild";
import { copyFileSync, mkdirSync } from "node:fs";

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
copyFileSync("web/index.html", "public/index.html");
copyFileSync("web/style.css", "public/style.css");
