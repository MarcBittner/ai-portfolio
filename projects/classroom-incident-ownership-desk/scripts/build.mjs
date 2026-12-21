import { build } from "esbuild";
import { cpSync, mkdirSync } from "node:fs";

mkdirSync("dist/public", { recursive: true });
await build({ entryPoints: ["server.ts"], bundle: true, platform: "node", target: "node20", outfile: "dist/server.js" });
await build({ entryPoints: ["web/main.tsx"], bundle: true, minify: true, target: "es2020", outfile: "dist/public/app.js", define: { "process.env.NODE_ENV": '"production"' } });
cpSync("web/index.html", "dist/public/index.html");
cpSync("web/style.css", "dist/public/style.css");
