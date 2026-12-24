import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

const asyncify = fileURLToPath(new URL("node_modules/@php-wasm/web-8-3/asyncify", import.meta.url));

export default defineConfig({
  resolve: { alias: { "php-loader": `${asyncify}/php_8_3.js` } },
  plugins: [{ name: "wasm-path", enforce: "pre", load: (id) => (id.endsWith(".wasm") ? `export default ${JSON.stringify(id)}` : null) }],
  test: {
    include: ["tests/*.test.ts"],
    maxConcurrency: 4,
    testTimeout: 60_000,
    server: { deps: { inline: [/@php-wasm/] } },
  },
});
