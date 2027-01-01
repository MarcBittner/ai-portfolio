import { spawnSync } from "node:child_process";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { expect, it } from "vitest";
import type { Bundle } from "../src/core/types.ts";
import { SAMPLES } from "../src/sample/index.ts";

const run = (b: Bundle) => {
  const dir = mkdtempSync(join(tmpdir(), "rehearsal-"));
  const names: Record<keyof Bundle, string> = {
    running: "running.yaml", candidate: "candidate.yaml", destination: "destination.yaml", schema: "schema.sql",
    migrations: "migrations.sql", runningQueries: "running-queries.sql", candidateQueries: "candidate-queries.sql",
  };
  for (const [k, f] of Object.entries(names)) writeFileSync(join(dir, f), b[k as keyof Bundle]);
  return spawnSync(process.execPath, ["src/cli.ts", dir], { encoding: "utf8" });
};

it("gives a pipeline exit code 1 for hold, 0 for go and 2 for a file it cannot read", () => {
  const hold = run(SAMPLES[0].bundle);
  expect([hold.status, hold.stderr.includes("Error")]).toEqual([1, false]);
  expect(hold.stdout).toContain("**HOLD**");
  const patch = SAMPLES[1].bundle;
  expect(run({ ...patch, destination: patch.destination.replace("images:\n", "images:\n  - { repository: hub/intel-api, tag: 4.7.2, signed: true }\n") }).status).toBe(0);
  const bad = run({ ...patch, schema: "CREATE TABLE (" });
  expect([bad.status, bad.stderr]).toEqual([2, expect.stringContaining("schema.sql, line 1")]);
}, 60_000);
