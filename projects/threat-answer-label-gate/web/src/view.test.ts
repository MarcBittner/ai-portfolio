import { describe, expect, it } from "vitest";
import type { Check, Finding, Overview, Unread } from "./types";
import { dayOptions, firstItem, itemsOf, pieces, startScores, tone, worst } from "./view";

const f = (id: string, start: number, end: number, more: Partial<Finding> = {}): Finding => ({
  id, answer: "A", kind: "safe", value: "", title: "", quote: "", start, end, found_by: "rules", verdict: "agree", severity: null,
  because: "", harm: "", evidence: [], ruling: null, newest: null, ...more,
});
const u = (id: string, start: number, end: number): Unread => ({ id, text: "", start, end, ruling: null, severity: null });
const zero = { critical: 0, major: 0, minor: 0, not_found: 0, agree: 0 };
const answer = (findings: Finding[], unread: Unread[] = [], counts = {}) => ({ findings, unread, later: [], counts: { ...zero, ...counts } });

describe("marked passages", () => {
  it("gives the text back unchanged and joins overlapping claims", () => {
    const text = "Use T1190 (Name) and 7.4.3 now.";
    const got = pieces(text, itemsOf(answer([f("t", 4, 16), f("n", 4, 9), f("v", 21, 26)])));
    expect(got.map((p) => p.text).join("")).toBe(text);
    expect(got.filter((p) => p.items.length).map((p) => [p.text, p.items.length])).toEqual([["T1190 (Name)", 2], ["7.4.3", 1]]);
  });
  it("counts an emoji as one character, as the server does", () => {
    expect(pieces("🔥 go 7.4.3", itemsOf(answer([f("v", 5, 10)])))[1].text).toBe("7.4.3");
  });
  it("leaves out what has no place in the text", () => {
    expect(pieces("abc", itemsOf(answer([f("o", -1, -1, { severity: "critical" })])))).toEqual([{ text: "abc", items: [] }]);
  });
});

it("shows the most serious claim of a passage, and a ruling lifts it", () => {
  const bad = f("x", 0, 1, { verdict: "disagree", severity: "critical" });
  expect(worst(itemsOf(answer([f("y", 0, 1), bad])))).toBe("critical");
  const ruled = { ...bad, severity: null, ruling: { id: "x", basis: "", ruling: "ok" as const, reason: "checked" } };
  expect(tone({ ...ruled, read: true })).toBe("agree");
  expect(tone({ ...u("s", 0, 1), read: false })).toBe("unread");
});

it("starts scores at the highest value the findings allow and opens the worst finding", () => {
  const c = { answers: { A: answer([f("ok", 0, 1)], [], { major: 1 }), B: answer([f("b", 0, 1, { severity: "critical", verdict: "disagree" })], [], { critical: 1 }) } } as unknown as Check;
  expect(startScores(c).A.accuracy).toBe(3);
  expect(startScores(c).B.accuracy).toBe(2);
  expect(firstItem(c)).toBe("b");
});

it("lists days newest first and says what changed", () => {
  const o: Overview = { newest: "2026-05-25", days: ["2026-05-11", "2026-05-25"], rows: [{ ref: "ADV revision 2", date: "2026-05-25", about: "", says: "" }] };
  expect(dayOptions(o, ["2026-05-14"]).map((d) => d.text)).toEqual(["25 May 2026 (newest, ADV revision 2)", "14 May 2026", "11 May 2026"]);
});
