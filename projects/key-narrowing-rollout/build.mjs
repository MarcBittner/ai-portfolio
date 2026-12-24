import { build } from "esbuild";
const node = { bundle: true, platform: "node", target: "node22", format: "esm", minifySyntax: true,
  // oidc-provider tells its token types apart by the name of their class.
  keepNames: true, legalComments: "none", logLevel: "warning",
  banner: { js: "import { createRequire as __cr } from 'node:module'; const require = __cr(import.meta.url);" } };
await build({ ...node, outdir: "dist", entryPoints: { control: "src/control/main.ts", gateway: "src/gateway/main.ts", callers: "src/callers/main.ts" }, external: ["pg-native"] });
await build({ ...node, outfile: "dist/narrow.js", entryPoints: ["src/cli.ts"], banner: { js: "#!/usr/bin/env node" } });
