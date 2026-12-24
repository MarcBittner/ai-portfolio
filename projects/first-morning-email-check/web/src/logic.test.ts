import { describe, expect, it } from "vitest";
import { columns, decode, isOpen, notes, onlySome } from "./logic";
import type { Option, Point, Result } from "./types";

const mail = (...lines: string[]) => ({ seller: "Ann", to: "ann@x.example", lines, notes: [] });
const opt = (value: string, lines: string[], more: Partial<Option> = {}): Option =>
  ({ value, label: value.toUpperCase(), likely: true, email: mail(...lines), breaks: [], clash: null, ...more });
const point = (options: Option[], more: Partial<Point> = {}): Point =>
  ({ id: "stage:X", title: "What is X?", why: "Not standard.", evidence: [], options, suggestion: "won", reason: "It fits.", sellers: [], answer: null, ...more });

describe("columns", () => {
  it("puts options with the same email side by side in one column", () => {
    const c = columns(point([opt("open", ["a", "b"]), opt("won", ["a"]), opt("lost", ["a"])]));
    expect(c.map((x) => x.options.map((o) => o.value))).toEqual([["open"], ["won", "lost"]]);
    expect([...onlySome(c)]).toEqual(["b"]);
  });
  it("keeps the same email apart when only one of them breaks the report", () => {
    expect(columns(point([opt("open", ["a"], { breaks: ["Ann"] }), opt("won", ["a"])]))).toHaveLength(2);
  });
  it("shows an unlikely option only once it is chosen", () => {
    const o = [opt("a", ["a"]), opt("b", ["b"], { likely: false })];
    expect(columns(point(o))).toHaveLength(1);
    expect(columns(point(o, { answer: "b" }))).toHaveLength(2);
  });
});

it("waiting for a complete export is not an answer that lets the email go", () => {
  expect(isOpen(point([], { id: "missing:accounts", answer: "wait" }))).toBe(true);
  expect(isOpen(point([], { answer: "won" }))).toBe(false);
});

it("notes list what was decided and what is left to ask", () => {
  const r: Result = {
    today: "2027-03-09", settled: [], totals: [], counts: {}, dropped: [],
    points: [point([opt("won", [])], { answer: "won" }), point([opt("won", [])], { id: "stage:Y", title: "What is Y?" })],
    sellers: [{ id: "1", name: "Ann", market: "", to: null, waits_for: [], problem: "No mailbox.", ready: false, lines: [], notes: [] }],
  };
  const text = notes(r);
  expect(text).toContain("0 of 1 sellers");
  expect(text).toContain("- What is X? WON. It fits.");
  expect(text).toMatch(/To ask the customer:\n- What is Y\?/);
  expect(text).toContain("- Ann: No mailbox.");
});

it("keeps accents of files saved by an older spreadsheet", () => {
  expect(decode(new Uint8Array([0x4a, 0x6f, 0x73, 0xe9]).buffer)).toBe("José");
  expect(decode(new TextEncoder().encode("José").buffer as ArrayBuffer)).toBe("José");
});
