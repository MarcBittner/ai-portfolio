// Compiles every build twice, in two folders with different names and at two clock times, and fails unless the
// two files are identical byte for byte. Usage: node scripts/build.mjs [--src <dir>] [--out <dir>]
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { cpSync, mkdtempSync, readFileSync, rmSync, writeFileSync, mkdirSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { benchDefines, flightDefines, setup } from "./flags.mjs";

const root = fileURLToPath(new URL("..", import.meta.url));
const option = (name, fallback) => {
  const at = process.argv.indexOf(name);
  return at < 0 ? fallback : resolve(process.argv[at + 1]);
};
const source = option("--src", join(root, "cpp"));
const out = option("--out", join(root, "src/silentsensor/static/builds"));
const clang = process.env.CLANGXX || "clang++";
// An unwrapped compiler, as the flake uses it, has to be told where its own headers are.
const headers = process.env.CLANG_HEADERS ? ["-resource-dir", process.env.CLANG_HEADERS] : [];

// The one line changed in the fourth build, after the release list was signed.
const LINE = /^constexpr int32_t kMaxAgeMs = .*$/m;
const CHANGED = "constexpr int32_t kMaxAgeMs = 1500;  // fewer complaints from a slow line";

const builds = [
  { file: "bench.wasm", unit: "bench.cpp", defines: benchDefines() },
  ...setup.waits_ms.map((w) => ({ file: `wait-${w}.wasm`, unit: "flight.cpp", defines: flightDefines(w), wait: w })),
  { file: "wait-200-changed.wasm", unit: "flight.cpp", defines: flightDefines(200), wait: 200, changed: true },
];

function compile(build, folder) {
  cpSync(source, join(folder, "cpp"), { recursive: true });
  if (build.changed) {
    const path = join(folder, "cpp", build.unit);
    writeFileSync(path, readFileSync(path, "utf8").replace(LINE, CHANGED));
  }
  execFileSync(clang, ["--target=wasm32", ...headers, "-std=c++17", "-O2", "-nostdlib", "-ffreestanding", "-fno-builtin",
    "-mbulk-memory", "-fno-exceptions", "-fno-rtti", "-ffp-contract=off", "-fvisibility=hidden", "-Wall", "-Wextra",
    "-Werror", `-ffile-prefix-map=${folder}=.`, ...build.defines, "-Wl,--no-entry", "-Wl,--strip-all",
    `-Wl,--export=${build.unit === "bench.cpp" ? "bench_init" : "fsw_reset"}`,
    ...(build.unit === "bench.cpp"
      ? ["bench_step", "bench_frame", "bench_height_mm", "bench_touch_speed", "bench_touch_ms", "bench_fault_ms"]
      : ["fsw_rx", "fsw_step", "fsw_state", "fsw_log_count", "fsw_log"]
    ).map((name) => `-Wl,--export=${name}`),
    join(folder, "cpp", build.unit), "-o", join(folder, build.file)], { cwd: folder, stdio: "pipe" });
  return readFileSync(join(folder, build.file));
}

const folders = ["first-build-", "a-second-and-longer-folder-name-"].map((p) => mkdtempSync(join(tmpdir(), p)));
const made = new Map();
try {
  const first = builds.map((build) => compile(build, folders[0]));
  Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 1100); // so that a build time would differ
  builds.forEach((build, i) => {
    if (!first[i].equals(compile(build, folders[1]))) {
      throw new Error(`${build.file}: two compilations of the same source differ`);
    }
    made.set(build, first[i]);
  });
} finally {
  folders.forEach((folder) => rmSync(folder, { recursive: true, force: true }));
}

mkdirSync(out, { recursive: true });
const sha256 = (bytes) => createHash("sha256").update(bytes).digest("hex");
for (const [build, bytes] of made) {
  writeFileSync(join(out, build.file), bytes);
  console.log(`${sha256(bytes)}  ${build.file}  ${bytes.length} bytes, identical twice`);
}
const original = readFileSync(join(source, "flight.cpp"), "utf8").match(LINE)[0];
writeFileSync(join(out, "changed-line.json"), JSON.stringify({ file: "flight.cpp", before: original, after: CHANGED }) + "\n");
