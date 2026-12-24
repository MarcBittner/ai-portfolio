import { expect, test } from "vitest";
import type { Effect, State } from "./types";
import { change, day, groupHarms, harmLine, headline, plusDays, publishLabel, restoreLabel, screenAt, verdictLine } from "./view";

const state = (lockedOut: number, leaked: number, librariesLockedOut = 1) => ({ totals: { lockedOut, leaked }, librariesLockedOut }) as State;
const effect = (kind: string, who: string, reads = 0): Effect => ({ kind, who, reads, what: "", why: "" });

test("the headline names the worst thing that is still true", () => {
  expect(headline(state(784, 64, 6))).toBe("6 libraries were turned away 784 times from journals they pay for");
  expect(headline(state(1, 0))).toBe("1 library was turned away 1 time from journals they pay for");
  expect(headline(state(0, 3, 0))).toContain("without paying");
  expect(headline(state(0, 0, 0))).toContain("Every reader");
});

test("the harm of a change is summed by kind and a quiet library counts once", () => {
  expect(harmLine([effect("newLeak", "A", 34), effect("newLeak", "B", 19), effect("silentLeak", "C"), effect("silentLeak", "C")]))
    .toBe("lets in 53 unpaid reads and opens unpaid issues that nobody read yet at 1 library");
  expect(harmLine([effect("newLockout", "A", 1)])).toBe("shuts out 1 paid read");
});

test("dates and differences", () => {
  expect(day("2026-02-07")).toBe("7 Feb 2026");
  expect(plusDays("2026-02-07", 28)).toBe("2026-03-07");
  expect(change(784, 356)).toBe("−428");
  expect(change(5, 5)).toBe("no change");
});

test("harms are grouped by kind, then by library, with the reads added up", () => {
  const groups = groupHarms([effect("newLeak", "A", 34), effect("newLeak", "B", 16), effect("newLeak", "A", 19), effect("silentLeak", "A")]);
  expect(groups.map((g) => [g.kind, g.libraries.map((l) => [l.who, l.reads, l.lines.length])])).toEqual([["newLeak", [["A", 53, 2], ["B", 16, 1]]], ["silentLeak", [["A", 0, 1]]]]);
});

test("a safe change does not claim that the week is clean", () => {
  expect(verdictLine({ blocked: false, harms: [] })).toBe("Safe to publish: this change shuts out no paid read and lets in no new unpaid one");
  expect(verdictLine({ blocked: true, harms: [effect("newLockout", "A", 428)] })).toBe("Stopped: this change shuts out 428 paid reads");
});

test("the address of the page names the screen, and an unknown one opens the first", () => {
  expect(screenAt("#versions")).toBe("Versions");
  expect(screenAt("#check-one-reader")).toBe("Check one reader");
  expect(screenAt("")).toBe("Turned away");
  expect(screenAt("#nonsense")).toBe("Turned away");
});

test("the buttons of the guided path carry the names the README gives", () => {
  expect(publishLabel(2)).toBe("Publish as version 2");
  expect(restoreLabel(1)).toBe("Preview going back to version 1");
});
