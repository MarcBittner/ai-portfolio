import { execFileSync } from "node:child_process";
import { readdirSync, readFileSync, writeFileSync, existsSync, rmSync } from "node:fs";
import { gzipSync } from "node:zlib";

const dist = new URL("../dist/", import.meta.url).pathname;
const assets = readdirSync(dist + "assets").filter((f) => /\.(js|css)$/.test(f));
const html = readFileSync(dist + "index.html", "utf8");
const chunks = assets.map((f) => {
  const buf = readFileSync(dist + "assets/" + f);
  return { file: f, kind: f.endsWith(".css") ? "css" : "js", bytes: buf.length, gzip: gzipSync(buf).length, initial: html.includes("assets/" + f) };
});

let tests = { available: false };
const out = new URL("../.vitest-report.json", import.meta.url).pathname;
try {
  execFileSync("npx", ["vitest", "run", "--reporter=json", "--outputFile=" + out], { stdio: "ignore", cwd: new URL("../", import.meta.url).pathname });
} catch {
  /* a failing run still writes the report */
}
if (existsSync(out)) {
  const r = JSON.parse(readFileSync(out, "utf8"));
  const files = r.testResults.map((t) => ({
    name: t.name.split("/src/")[1] ?? t.name,
    passed: t.assertionResults.filter((a) => a.status === "passed").length,
    total: t.assertionResults.length,
  }));
  const a11y = r.testResults.flatMap((t) => t.assertionResults).filter((a) => /a11y|axe/i.test(a.fullName)).map((a) => ({ name: (a.ancestorTitles?.[0] ?? a.title).replace(/^a11y:?\s*/, ""), ok: a.status === "passed" }));
  tests = { available: true, total: r.numTotalTests, passed: r.numPassedTests, failed: r.numFailedTests, files, a11y };
  rmSync(out);
}
let backend = 0;
try {
  backend = Number(readFileSync(new URL("../backend-tests.txt", import.meta.url), "utf8").trim()) || 0;
} catch {
  /* not built through Docker */
}
const info = { available: true, built_at: new Date().toISOString(), chunks, tests, backend_tests: backend };
writeFileSync(dist + "build-info.json", JSON.stringify(info));
const totalGz = chunks.filter((c) => c.initial).reduce((n, c) => n + c.gzip, 0);
console.log(`build-info: ${chunks.length} assets, initial ${(totalGz / 1024).toFixed(1)} KB gzip, tests ${tests.passed ?? "n/a"}/${tests.total ?? "n/a"}`);
