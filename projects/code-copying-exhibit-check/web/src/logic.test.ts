import { expect, test } from "vitest";
import { EMPTY, addPassage, follow, markWords, nextProblem, pieces, status, usable, verdictLine } from "./logic";
import type { Finding, Matter, Passage, Result } from "./types";

const place = (file: string, lines: [number, number][], whole: [number, number]) => ({ file, lines, whole, date: "" });
const passage = (id: string, verdict: Passage["verdict"], a: [number, number], b: [number, number], more: Partial<Passage> = {}): Passage => ({
  id, verdict, text: "", question: "", answer: "", tokens: 9, marks: [], weight: 0, source: null, origin: null, near: null, public_share: 0,
  public_lines: [], ours: place("A", [a], a), theirs: place("B", [b], b), ...more,
});
const finding = (id: string, status: Finding["status"], more: Partial<Finding> = {}): Finding => ({
  id, status, head: "", text: "", finding: "stands", passage: null, also: [], wording: [], fix: null, ...more,
});
const result = (entries: Finding[], missing: string[] = [], passages: Passage[] = []): Result => ({
  entries, missing, passages, shortened: false, totals: { accused: 0, matched: 0, public: 0, before: 0, thin: 0, left: 0 },
  open: { calls: 0, missing: 0, words: 0, wording: 0 },
});
const code = [{ name: "A", text: "x", dates: "" }];
const matter: Matter = { ...EMPTY, ours: code, theirs: code, entries: [
  { id: "3", what: "w", call: "copied", reason: "", ours: { file: "A", lines: [1, 50] }, theirs: { file: "B", lines: [1, 40] } },
] };

test("following narrow advice moves the lines and keeps the rest", () => {
  const m = follow(matter, finding("3", "narrow", { fix: { call: "copied", ours: [5, 9], theirs: [7, 11] } }));
  expect(m.entries[0]).toEqual({ ...matter.entries[0], ours: { file: "A", lines: [5, 9] }, theirs: { file: "B", lines: [7, 11] } });
  expect(matter.entries[0].ours.lines).toEqual([1, 50]);
});

test("following remove advice only changes the call", () => {
  const m = follow(matter, finding("3", "remove", { fix: { call: "public" } }));
  expect(m.entries[0].call).toBe("public");
  expect(m.entries[0].ours.lines).toEqual([1, 50]);
});

test("a missing passage becomes an entry with a new number", () => {
  const m = addPassage(matter, passage("P2", "stands", [4, 9], [14, 19]));
  expect(m.entries[1]).toMatchObject({ id: "4", call: "copied", what: "", ours: { lines: [4, 9] }, theirs: { lines: [14, 19] } });
});

test("the next problem goes on from the last one and starts again at the top", () => {
  const r = result([finding("1", "narrow"), finding("2", "holds"), finding("3", "remove")], ["P1"]);
  expect(nextProblem(r)).toBe("1");
  expect(nextProblem(r, "1")).toBe("3");
  expect(nextProblem(r, "3")).toBe("P1");
  expect(nextProblem(r, "P1")).toBe("1");
  expect(nextProblem(result([finding("2", "holds")]))).toBeNull();
});

test("the headline counts what is open", () => {
  expect(verdictLine(result([finding("3", "remove")], ["P1"]), matter)).toBe("Not yet. 1 of 1 calls would not hold, and 1 shared passage is missing.");
  expect(verdictLine(result([finding("3", "holds")], ["P1", "P2"]), matter)).toBe("Not yet. 2 shared passages are not in the exhibit.");
  expect(verdictLine(result([finding("3", "overruled")]), matter)).toMatch(/^Yes/);
  expect(verdictLine(result([]), EMPTY)).toMatch(/^Add code/);
});

test("changed lines inside public code are shown apart", () => {
  const p = passage("P1", "stands", [1, 9], [1, 9], { ours: place("A", [[4, 5]], [1, 9]) });
  const s = status(result([], [], [p, passage("P2", "public", [9, 12], [9, 12])]), "P1", "ours");
  expect([s.get(3), s.get(4), s.get(5), s.get(6), s.get(12), s.get(13)]).toEqual(["public", "stands", "stands", "public", "public", undefined]);
});

test("marks are found as whole words, also with signs that mean something in a pattern", () => {
  expect(pieces("a * 0.85 + b(c)", ["0.85"])).toEqual([{ text: "a * ", mark: false }, { text: "0.85", mark: true }, { text: " + b(c)", mark: false }]);
  expect(pieces("10.85", ["0.85"])).toEqual([{ text: "10.85", mark: false }]);
  expect(pieces("$x[1", ["x[1", ""]).length).toBeGreaterThan(0);
  const p = passage("P", "stands", [1, 1], [1, 1], { marks: [{ kind: "swap", title: "", items: ["stop → task"], ours: [], theirs: [], weight: 1 }] });
  expect([markWords(p, 0), markWords(p, 1)]).toEqual([["stop"], ["task"]]);
});

test("kept work in another form is not opened", () => {
  expect(usable(matter)).toBe(matter);
  expect(usable(null)).toBeNull();
  expect(usable({ a: 1 } as unknown as Matter)).toBeNull();
});
