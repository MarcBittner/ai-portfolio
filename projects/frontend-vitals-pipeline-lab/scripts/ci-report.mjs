import { spawnSync } from "node:child_process";
import { mkdirSync, readdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { gzipSync } from "node:zlib";
import { join } from "node:path";

const STAGES = [
  ["eslint", "npx eslint ."],
  ["prettier", "npx prettier --check ."],
  ["typecheck", "npx tsc -p tsconfig.json --noEmit && npx tsc -p web/tsconfig.json"],
  ["vitest", "npx vitest run --root web"],
  ["build", "npm run build"],
];
const BUDGET_KB_GZIP = 90;

const stages = [];
for (const [name, cmd] of STAGES) {
  const t = Date.now();
  const r = spawnSync(cmd, {
    shell: true,
    encoding: "utf8",
    env: { ...process.env, NO_COLOR: "1", FORCE_COLOR: "0" },
  });
  const out = `${r.stdout}${r.stderr}`
    .split("\n")
    .filter((l) => l.trim() && !/deprecated|manualchunks|chunkSizeWarning/i.test(l))
    .slice(-6)
    .join("\n");
  stages.push({
    name,
    cmd,
    ok: r.status === 0,
    seconds: +((Date.now() - t) / 1000).toFixed(1),
    tail: out,
  });
  console.log(`${r.status === 0 ? "ok  " : "FAIL"} ${name}`);
  if (r.status !== 0) {
    console.log(`${r.stdout}${r.stderr}`.split("\n").slice(0, 40).join("\n"));
    process.exit(1);
  }
}

const assets = join("dist", "web", "assets");
const bundle = readdirSync(assets)
  .filter((f) => f.endsWith(".js") || f.endsWith(".css"))
  .map((f) => {
    const buf = readFileSync(join(assets, f));
    const lazy = f.startsWith("axe");
    return {
      file: f.replace(/-[\w-]{8}\./, "."),
      lazy,
      kb: +(statSync(join(assets, f)).size / 1024).toFixed(1),
      gzipKb: +(gzipSync(buf).length / 1024).toFixed(1),
    };
  });
const totalGzipKb = +bundle
  .filter((b) => !b.lazy)
  .reduce((s, b) => s + b.gzipKb, 0)
  .toFixed(1);
const budget = { limitKbGzip: BUDGET_KB_GZIP, totalGzipKb, ok: totalGzipKb <= BUDGET_KB_GZIP };
stages.push({
  name: "bundle budget",
  cmd: `total gzip <= ${BUDGET_KB_GZIP} kB`,
  ok: budget.ok,
  seconds: 0,
  tail: `${totalGzipKb} kB gzip`,
});
mkdirSync("dist", { recursive: true });
writeFileSync(
  "dist/build-report.json",
  JSON.stringify(
    { builtAt: new Date().toISOString(), node: process.version, stages, bundle, budget },
    null,
    2,
  ),
);
console.log(`bundle ${totalGzipKb} kB gzip (limit ${BUDGET_KB_GZIP})`);
process.exit(budget.ok ? 0 : 1);
