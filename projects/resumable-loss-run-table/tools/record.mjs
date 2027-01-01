// Records what a Claude model answers for each page, once, while building.
// usage: node tools/record.mjs <name> <model> <prompt file> <packet|tests> [limit or 0] [trim]
import { spawn } from "node:child_process";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";

const [name, model, promptFile, set, limit] = process.argv.slice(2);
const root = new URL("../", import.meta.url);
const prompt = readFileSync(new URL(promptFile, root), "utf8");
const trim = process.argv[7] === "trim";
const pages = JSON.parse(readFileSync(new URL("data/pages.json", root), "utf8"))[set].slice(0, Number(limit) || undefined);
const out = new URL(`data/recorded/${name}.json`, root);
const done = existsSync(out) ? JSON.parse(readFileSync(out, "utf8")) : { pages: {} };

const ask = (text) => new Promise((resolve, reject) => {
  const child = spawn("claude", ["-p", "--model", model, "--setting-sources", "", "--strict-mcp-config", "--tools", "",
    "--output-format", "json", "--system-prompt", prompt], { cwd: tmpdir() });
  let stdout = "";
  child.stdout.on("data", (d) => (stdout += d));
  child.on("close", (code) => {
    try {
      const r = JSON.parse(stdout);
      if (r.is_error) throw new Error(r.result);
      const u = r.usage;
      resolve({
        answer: r.result, model: Object.keys(r.modelUsage)[0],
        tokensIn: u.input_tokens + u.cache_creation_input_tokens + u.cache_read_input_tokens,
        tokensOut: u.output_tokens, ms: r.duration_api_ms,
      });
    } catch (e) {
      reject(new Error(`exit ${code}: ${e.message} ${stdout.slice(0, 300)}`));
    }
  });
  child.stdin.end(text);
});

const todo = pages.filter((p) => !done.pages[p.id]);
let next = 0;
await Promise.all(Array.from({ length: 6 }, async () => {
  while (next < todo.length) {
    const p = todo[next++];
    // "trim" is the new version's token saving: lines that start a column and hold no figure are left out.
    const numbered = p.text.split("\n").map((l, i) => (trim && !/\d|^\s/.test(l) ? null : `${i + 1}| ${l}`)).filter((l) => l !== null).join("\n");
    try {
      done.pages[p.id] = await ask(numbered);
    } catch (e) {
      console.error(p.id, e.message);
    }
  }
}));
done.recorded = new Date().toISOString().slice(0, 10);
done.prompt = promptFile;
const ordered = Object.fromEntries(Object.keys(done.pages).sort().map((k) => [k, done.pages[k]]));
writeFileSync(out, JSON.stringify({ recorded: done.recorded, prompt: done.prompt, pages: ordered }, null, 1) + "\n");
console.log(name, Object.keys(ordered).length, "pages", [...new Set(Object.values(ordered).map((a) => a.model))]);
