import { execFile } from "node:child_process";

export interface TestRun { ok: boolean; tests: number; pass: number; fail: number; output: string; at: string }

let cached: { run: TestRun; at: number } | null = null;
let inflight: Promise<TestRun> | null = null;
const TTL_MS = 120_000;
export const TEST_TARGET = "test/*.test.ts";

export function runTests(): Promise<TestRun> {
  if (cached && Date.now() - cached.at < TTL_MS) return Promise.resolve(cached.run);
  inflight ??= new Promise<TestRun>((resolve) => {
    const dir = new URL("../", import.meta.url).pathname;
    execFile(process.execPath, ["--test", "--test-reporter=spec", TEST_TARGET], { cwd: dir, timeout: 90_000, maxBuffer: 1 << 20 }, (err, stdout, stderr) => {
      const out = (stdout + stderr).replace(/\u001b\[[0-9;]*m/g, "");
      const n = (k: string) => Number(new RegExp(`${k} (\\d+)`).exec(out)?.[1] ?? 0);
      const run: TestRun = { ok: !err, tests: n("tests"), pass: n("pass"), fail: n("fail"), output: out.slice(-6000), at: new Date().toISOString() };
      cached = { run, at: Date.now() };
      inflight = null;
      resolve(run);
    });
  });
  return inflight;
}
