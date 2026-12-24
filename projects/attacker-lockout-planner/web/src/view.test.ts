import { expect, test } from "vitest";
import type { Report } from "./types";
import { headline, move, restore, runbook } from "./view";

const step = { id: "a", label: "Turn off\nthe key", about: "", breaks: [], minutes: 2, commands: ["aws one"], clock: "14:02", undone: "", closed_by: null };
const base: Report = {
  rows: [], steps: [step], locked_out: false, held_now: 3, ways: 13, locked_at: null, locked_minutes: null, evidence: [], start: "14:00", warnings: [], gate: [], menu: [], services: [],
};

test("the headline counts what still works and names steps that did not hold", () => {
  expect(headline(base).detail).toBe("After 1 step, 3 of 13 ways in still work.");
  expect(headline({ ...base, steps: [{ ...step, undone: "x" }] }).detail).toContain("1 step came too early");
  expect(headline({ ...base, steps: [{ ...step, undone: "x", closed_by: 2 }] }).detail).not.toContain("too early");
  expect(headline({ ...base, locked_out: true, locked_at: "14:28", locked_minutes: 28 }).title).toBe("Locked out at 14:28");
  expect(headline({ ...base, locked_out: true, gate: [{ ok: false, title: "a", detail: "" }, { ok: true, title: "b", detail: "" }] }).detail).toContain("1 check is still open");
});

test("moving a step keeps the others and stops at the ends", () => {
  expect(move(["a", "b", "c"], 0, 1)).toEqual(["b", "a", "c"]);
  expect(move(["a", "b"], 0, -1)).toEqual(["a", "b"]);
});

test("a label with a line break cannot leave its comment line", () => {
  expect(runbook(base)).toContain("# Step 1, done by 14:02: Turn off the key\naws one");
});

test("damaged stored work is ignored", () => {
  for (const bad of [null, "{", '{"documents":{"iam":1},"plan":[]}']) expect(restore(bad)).toBeNull();
});
