import assert from "node:assert/strict";
import { test } from "node:test";
import { ask } from "../src/agent.js";
import { checkDraft } from "../src/check.js";
import { evaluate } from "../src/evaluate.js";
import { mapEntry, parseDate } from "../src/register.js";

test("an unmapped code or a missing field is unknown, never in force", () => {
  assert.equal(mapEntry({ doc: "x", st: "SUSP-7" }).status, "unknown");
  assert.equal(mapEntry({ doc: "x", state_code: "ACTIVE" }).status, "unknown");
  assert.equal(mapEntry(undefined).status, "unknown");
});

test("a date is converted only when its order is certain", () => {
  assert.equal(parseDate("14/03/2024"), "2024-03-14");
  assert.match(parseDate("03/04/2025"), /not certain/);
});

test("adding the register turns an open question into a cited answer", async () => {
  const before = await ask("Can DM-1001 still block us?", 1);
  assert.equal(before.findings[0].verdict, "not determined");
  const after = await ask("Can DM-1001 still block us?", 2);
  assert.equal(after.findings[0].verdict, "cannot block");
  assert.ok(after.findings[0].lines.some((l) => l.source === "register DM-1001"));
});

test("a register that is down or renamed a field leaves the answer open", async () => {
  for (const fault of ["down", "renamed_field"] as const) {
    assert.equal((await ask("Can DM-1002 still block us?", 3, fault)).findings[0].verdict, "not determined");
  }
});

test("the draft check names what the records contradict", () => {
  const r = checkDraft("DM-1001 is in force until 2036. DM-1002 is owned by Heron Seal Holdings. DM-1005 is in force.");
  assert.deepEqual(r.map((x) => x.result), ["contradicted", "supported", "not checked"]);
});

test("rules v2 gives no wrong answer at any stage and all right at the last", async () => {
  for (const s of [1, 2, 3] as const) assert.equal((await evaluate(s, "v2")).wrong, 0);
  assert.equal((await evaluate(3, "v2")).right, 8);
  assert.ok((await evaluate(1, "v1")).wrong > 0);
});
