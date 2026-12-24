import { expect, test } from "vitest";
import type { Decision, Plan, Result } from "./types";
import { blankChange, dollars, monday, moved, thursday } from "./view";

const decision = (over: Partial<Decision>) => ({ id: "a", title: "A", kind: "patch", until: null, patched_pct: null, options: [], ...over }) as Decision;
const result = (...decisions: Decision[]) => ({ decisions }) as unknown as Result;
const plan = {
  builds: [{ reads: { "GET /x": {} } }],
  changes: [{ id: "a", locked: null, patched_pct: null, endpoint: "GET /x", before: { v: 1 } }, { id: "b", locked: null, patched_pct: null }],
} as unknown as Plan;

test("a moved decision carries the reason its old choice fell away", () => {
  const after = decision({ kind: "wait", until: "2026-02-23", options: [{ kind: "patch", verdict: "Needs 3 mobile days and 1 is left." }] as never });
  expect(moved(result(decision({})), result(after))).toEqual([
    { title: "A", from: "Patch old apps first", to: "Wait until 23 February", why: "Needs 3 mobile days and 1 is left." },
  ]);
  expect(moved(result(after), result(after))).toEqual([]);
});

test("on Thursday the other decisions stay as they were on Monday", () => {
  const first = thursday(plan, result(decision({}), decision({ id: "b", kind: "keep" })), "a", 45);
  expect(first.changes.map((c) => [c.locked, c.patched_pct])).toEqual([[null, 45], ["keep", null]]);
  const second = thursday(first, result(decision({ kind: "wait" }), decision({ id: "b", kind: "keep" })), "a", 92);
  expect(second.changes.map((c) => [c.locked, c.patched_pct])).toEqual([[null, 92], ["keep", null]]);
  expect(monday(second)).toEqual(plan);
});

test("a new change starts from a response the plan already knows", () => {
  expect(blankChange(plan)).toMatchObject({ id: "change-1", endpoint: "GET /x", before: { v: 1 }, after: { v: 1 } });
});

test("money", () => {
  expect([dollars(-0.2), dollars(-1200), dollars(1090.4)]).toEqual(["$0", "-$1,200", "$1,090"]);
});
