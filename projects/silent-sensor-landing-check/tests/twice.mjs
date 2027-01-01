// A build time put into the source must stop the build. Skipped where clang cannot make WebAssembly.
import assert from "node:assert/strict";
import { execFileSync, spawnSync } from "node:child_process";
import { appendFileSync, cpSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("..", import.meta.url));
const clang = process.env.CLANGXX || "clang++";
const probe = spawnSync(clang, ["--target=wasm32", "-nostdlib", "-Wl,--no-entry", "-x", "c++", "-", "-o",
  "/dev/null"], { input: "" });
if (probe.status !== 0) {
  console.log("skipped: no clang with WebAssembly here");
  process.exit(0);
}
const work = mkdtempSync(join(tmpdir(), "timed-"));
const build = (source) => spawnSync("node", [join(root, "scripts/build.mjs"), "--src", source, "--out",
  join(work, "out")], { encoding: "utf8", timeout: 100000 });
try {
  const clean = build(join(root, "cpp"));
  assert.equal(clean.status, 0, clean.stderr);
  // With the same compiler version the committed files must come out again.
  if (execFileSync(clang, ["--version"], { encoding: "utf8" }).includes("clang version 18.1.3")) {
    for (const name of ["bench.wasm", "wait-60.wasm", "wait-200.wasm", "wait-500.wasm", "wait-200-changed.wasm"]) {
      assert.ok(readFileSync(join(work, "out", name)).equals(
        readFileSync(join(root, "src/silentsensor/static/builds", name))), `${name} is not what the source gives`);
    }
  }
  const timed = join(work, "cpp");
  cpSync(join(root, "cpp"), timed, { recursive: true });
  appendFileSync(join(timed, "flight.cpp"),
    '\nextern "C" __attribute__((used, visibility("default"))) const char* fsw_built() { return __TIME__; }\n');
  appendFileSync(join(timed, "bench.cpp"),
    '\nextern "C" __attribute__((used, visibility("default"))) const char* bench_built() { return __TIME__; }\n');
  const result = build(timed);
  assert.notEqual(result.status, 0, "the build went through with a build time in the source");
  assert.match(result.stderr, /differ/);
  console.log("ok");
} finally {
  rmSync(work, { recursive: true, force: true });
}
