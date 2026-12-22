import { build } from "esbuild";
import { cpSync, mkdirSync } from "node:fs";

mkdirSync("public", { recursive: true });
await build({ entryPoints: ["web/main.tsx"], bundle: true, minify: true, jsx: "automatic", outfile: "public/app.js", define: { "process.env.NODE_ENV": '"production"' } });
for (const f of ["index.html", "style.css"]) cpSync(`web/${f}`, `public/${f}`);
