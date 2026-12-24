import { expect, test } from "vitest";
import type { Finding, Row } from "./types";
import { pieces, restore, shown, START, suggestPhrase } from "./view";

const f = (level: Finding["level"], start: number, end: number): Finding => ({ level, start, end, kind: "", text: "", why: "" });

test("marks land on the words even after an emoji", () => {
  expect(pieces("🙂 Led it", [f("invented", 2, 5)]).map((p) => p.text)).toEqual(["🙂 ", "Led", " it"]);
});

test("the phrase to teach joins neighbouring words only", () => {
  const text = "Met big parents and district leaders";
  expect(suggestPhrase({ text, findings: [f("read", 4, 7), f("read", 20, 28), f("read", 29, 36)] })).toBe("district leaders");
});

test("a decided line stays in view under the filter it came from", () => {
  const row = { state: "invented", flagged: false, findings: [f("read", 0, 1)] } as Row;
  expect(shown([row], "unread")).toHaveLength(1);
  expect(shown([row], "invented")).toHaveLength(1);
});

test("a broken saved session starts fresh", () => {
  for (const bad of [null, "", "{", "[]", '{"run":3}', JSON.stringify({ ...START, watch: {} })]) expect(restore(bad)).toBe(START);
  expect(restore(JSON.stringify({ ...START, guard: true })).guard).toBe(true);
});
