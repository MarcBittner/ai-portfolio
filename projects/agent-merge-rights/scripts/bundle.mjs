import { build } from "esbuild";

const shared = {
  bundle: true, platform: "node", target: "node24", format: "esm", minify: true, legalComments: "none", logLevel: "warning",
  absWorkingDir: new URL("..", import.meta.url).pathname,
  banner: { js: 'import { createRequire as __cr } from "node:module"; import { fileURLToPath as __fu } from "node:url"; const require = __cr(import.meta.url), __filename = __fu(import.meta.url), __dirname = __fu(new URL(".", import.meta.url));' },
};

export default async function setup() {
  await build({ ...shared, entryPoints: { cli: "src/node/cli.ts", "run-worker": "src/node/run-worker.ts", server: "src/node/server.ts" }, outdir: "dist", outExtension: { ".js": ".mjs" } });
}

if (process.argv[1] === import.meta.filename) await setup();
