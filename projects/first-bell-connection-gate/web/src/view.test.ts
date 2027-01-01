import { expect, test } from "vitest";
import type { Fix, Replay } from "./types";
import { answerTime, colour, diff, niceTop, plans, stack } from "./view";

test("diff shows the one changed line and files that are new", () => {
  expect(diff({ a: "x\ny: 14\nz" }, { a: "x\ny: 30\nz", b: "new" })).toEqual([
    { file: "a", kind: "-", text: "y: 14" }, { file: "a", kind: "+", text: "y: 30" }, { file: "b", kind: "+", text: "new" },
  ]);
  expect(diff({ a: "1\n2\n3" }, { a: "1\n9\n2\n3\n4" }).map((d) => d.kind + d.text)).toEqual(["+9", "+4"]);
  expect(diff({ a: "1" }, {})).toEqual([{ file: "a", kind: "-", text: "1" }]);
});

test("someone is at the keyboard 13 minutes after the first refusal, and never after the replay", () => {
  const r = { times: ["08:00", "09:45"], first_refused: "08:39:15" } as Replay;
  expect(answerTime(r)).toBe("08:52");
  expect(answerTime({ ...r, first_refused: "09:44" })).toBe("09:41");
});

test("plans use only the fixes that are possible", () => {
  const fix = (id: string, ok: boolean) => ({ id, files: ok ? {} : null, why_not: ok ? null : "no" }) as Fix;
  expect(plans([fix("pool", false), fix("cap", true), fix("pooler", true)], "08:52", false)).toEqual([
    { name: "Cap first, then the pooler", steps: [{ at: "08:52", fix: "cap" }, { at: "08:55", fix: "pooler" }] },
  ]);
});

test("a name keeps its colour", () => {
  const first = colour("a");
  colour("b");
  expect(colour("a")).toBe(first);
});

test("stack and axis", () => {
  expect(stack([[1, 2], [3, 4]])).toEqual([[1, 2], [4, 6]]);
  expect(niceTop(374)).toEqual({ top: 400, step: 100 });
  expect(niceTop(0).top).toBeGreaterThan(0);
});
