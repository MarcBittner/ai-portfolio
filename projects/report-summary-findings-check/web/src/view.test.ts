import { expect, test } from "vitest";
import { rows, type Remark, type View } from "./view";

const remark = (summary: number | null, findings: number[]): Remark => ({
  id: "a", type: "side", summary, findings, message: "", status: "open", fix: null,
});

test("a summary sentence shows what it rests on, and a left-out finding gets its own row", () => {
  const view = {
    summary: [{ text: "x", source: "recorded", rests_on: [1], claims: 1 }],
    remarks: [remark(0, [0, 1]), remark(null, [2])],
  } as unknown as View;
  expect(rows(view).map((r) => [r.summary, r.findings])).toEqual([[0, [0, 1]], [null, [2]]]);
});
