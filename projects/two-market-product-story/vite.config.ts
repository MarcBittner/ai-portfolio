import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { defineConfig, type Plugin } from "vite";
import de from "./src/markets/de.json";
import us from "./src/markets/us.json";
import tokens from "./src/tokens.json";
import { body, head } from "./src/page";

function tokenCss(): string {
  const vars = [
    ...Object.entries(tokens.color).map(([k, v]) => `--c-${k}:${v}`),
    ...Object.entries(tokens.space).map(([k, v]) => `--s-${k}:${v}px`),
    ...Object.entries(tokens.type).map(([k, v]) => `--t-${k}:${v / 16}rem`),
    ...Object.entries(tokens.motion).map(([k, v]) => `--m-${k}:${v}ms`),
  ];
  return `<style>:root{${vars.join(";")}}</style>`;
}

const fill = (html: string, m: typeof us) =>
  html
    .replace("__LANG__", m.lang)
    .replace("<!--tokens-->", tokenCss())
    .replace("<!--head-->", head(m))
    .replace("<!--body-->", body(m));

// One prerendered page per market, so the story is readable with no JavaScript.
function markets(): Plugin {
  let build = false;
  return {
    name: "markets",
    configResolved: (c) => void (build = c.command === "build"),
    transformIndexHtml: (html) => (build ? html : fill(html, us)),
    closeBundle() {
      if (!build) return;
      const template = readFileSync("dist/index.html", "utf8");
      mkdirSync("dist/de", { recursive: true });
      writeFileSync("dist/de/index.html", fill(template, de));
      writeFileSync("dist/index.html", fill(template, us));
    },
  };
}

export default defineConfig({
  plugins: [markets()],
  build: { target: "es2022", assetsInlineLimit: 0, chunkSizeWarningLimit: 900, modulePreload: false },
  // The browser tests draw the scene in software, which takes its time on a busy runner.
  test: { fileParallelism: false, testTimeout: 180_000, hookTimeout: 60_000 },
});
