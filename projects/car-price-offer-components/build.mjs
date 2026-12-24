import { build } from "esbuild";
import { copyFileSync } from "node:fs";

const common = { bundle: true, sourcemap: false, jsx: "automatic", logLevel: "info" };
await build({ ...common, entryPoints: ["src/client/index.tsx"], outfile: "public/app.js", minify: true, format: "esm",
  define: { "process.env.NODE_ENV": '"production"', "globalThis.__DEV__": "false" } });
await build({ ...common, entryPoints: ["src/server/index.ts"], outfile: "dist/server.js", platform: "node", format: "cjs", packages: "external" });
copyFileSync("src/client/styles.css", "public/styles.css");
