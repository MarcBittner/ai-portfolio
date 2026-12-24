import { expect, test } from "vitest";
import type { Case, Row } from "./types";
import { lineDiff, marked, nextId, parseEarlier, parseTotal, restore, setAt, verdictOf } from "./view";

const row = (statuses: string[], route_right = false) => ({
  passed: false, route_right,
  steps: ["read", "lookup", "decide", "reply"].map((step, i) => ({ step, status: statuses[i], wrong: ["total"] })),
}) as unknown as Row;

test("the sentence names the step at fault and what it dragged along", () => {
  expect(verdictOf(row(["fault", "ok", "carried", "carried"]))).toBe(
    "Read request is at fault (total). Decide route and Write reply are wrong only because of it.");
  expect(verdictOf(row(["fault", "ok", "ok", "carried"], true))).toContain("The route is still right, by luck.");
});

test("marks cut the email without losing a character", () => {
  const email = "Total $100 from Acme Co";
  const parts = marked(email, { vendor: [16, 23], total: [6, 10], category: [7, 9] });
  expect(parts.map((p) => p.text).join("")).toBe(email);
  expect(parts.filter((p) => p.mark).map((p) => p.text)).toEqual(["$100", "Acme Co"]);
});

test("earlier orders and totals are read strictly", () => {
  expect(parseEarlier("2026-03-01, Smith, Jones & Co, $8,900.50\n\n").rows).toEqual([{ on: "2026-03-01", vendor: "Smith, Jones & Co", amount: 8900.5 }]);
  expect(parseEarlier("yesterday, X, 5").error).toContain("Line 1");
  expect(parseEarlier("2026-02-30, X, 5").error).toContain("does not exist");
  expect(parseEarlier("2026-13-01, X, 5").error).toContain("does not exist");
  expect(parseEarlier("2026-02-01, X, 5\n".repeat(21)).error).toContain("at most 20");
  expect(parseTotal("2000000000")).toBeUndefined();
  expect([parseTotal(" $1,200.50 "), parseTotal(""), parseTotal("0"), parseTotal("abc")]).toEqual([1200.5, null, undefined, undefined]);
});

test("a setting changes without touching the original", () => {
  const d = { read: { words: { supplies: "a" }, note: "" } };
  expect(setAt(d, "read.words.supplies", "b").read.words.supplies).toBe("b");
  expect(d.read.words.supplies).toBe("a");
});

test("ids go on from the highest", () => {
  expect(nextId([{ id: "R15" }, { id: "R02" }] as Case[])).toBe("R16");
});

test("prompt lines are shown as old and new", () => {
  expect(lineDiff("a\nb\nc", "a\nx\nc").map((l) => l.kind)).toEqual(["same", "old", "new", "same"]);
});

test("damaged saved work is dropped", () => {
  expect(restore(null)).toBeNull();
  expect(restore("{bad")).toBeNull();
  expect(restore('{"versions":[],"cases":[]}')).toBeNull();
});
