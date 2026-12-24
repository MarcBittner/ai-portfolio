import { execFile } from "node:child_process";
import { mkdtempSync, readFileSync, realpathSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { promisify } from "node:util";
import { ChangeStopped, type Case, type Engine } from "../lib/types";

const php = join(__dirname, "../../php");
export const sample = (n: number, file: "OrderHistory" | "OrderHistoryTest" = "OrderHistory") =>
  readFileSync(join(php, `samples/attempt-${n}/${file}.php`), "utf8");

/** The same PHP harness the browser runs, on the PHP of this machine. Faster, and a second opinion on the browser build. */
async function job(code: string, payload: object, tests = "<?php") {
  const dir = realpathSync(mkdtempSync(join(tmpdir(), "change-"))); // PHP names a file by its real path
  try {
    writeFileSync(join(dir, "OrderHistory.php"), code);
    writeFileSync(join(dir, "OrderHistoryTest.php"), tests);
    writeFileSync(join(dir, "job.json"), JSON.stringify(payload));
    try { await promisify(execFile)("php", [join(php, "src/run.php"), dir]); } catch { /* the result file says why */ }
    const result = JSON.parse(readFileSync(join(dir, "result.json"), "utf8"));
    if (result.stopped) throw new ChangeStopped(result.stopped);
    return result;
  } finally { rmSync(dir, { recursive: true }); }
}

export const native: Engine = {
  runCases: async (code: string, cases: Case[]) => (await job(code, { mode: "cases", cases })).traces,
  runTests: async (code: string, tests: string) => job(code, { mode: "tests" }, tests),
};
