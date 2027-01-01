import { readFileSync, writeFileSync } from "node:fs";
import { expect, it } from "vitest";
import { runCheck } from "../src/engine/run";
import { SAMPLE_AGREEMENT, SAMPLE_SQL } from "../src/engine/sample";

const file = new URL("../src/sample-result.json", import.meta.url);

// The page shows this file while PostgreSQL loads, so it must be what the engine really answers.
it("the result shown first is the result of a run", async () => {
  const now = JSON.parse(JSON.stringify(await runCheck({ sql: SAMPLE_SQL, agreement: SAMPLE_AGREEMENT, autoGrant: true })));
  if (process.env.UPDATE_SNAPSHOT) writeFileSync(file, `${JSON.stringify(now)}\n`);
  expect(JSON.parse(readFileSync(file, "utf8"))).toEqual(now);
});
