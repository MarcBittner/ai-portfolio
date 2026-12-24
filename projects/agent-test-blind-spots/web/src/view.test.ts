import { describe, expect, it } from "vitest";
import type { Report, Version } from "./types";
import { applyVersion, firstGap, headline, nextGap } from "./view";

const version = (id: number, result: Version["result"], line = 1): Version => ({
  id, line, start: 4, end: 9, original: "a > 3", replacement: "a >= 3", lineAfter: "if (a >= 3) {", kind: "boundary", result,
  noticedBy: null, tried: 5,
  gap: result === "missed" ? { call: "A.x(3)", method: "x", params: [], code: { kind: "returns", java: "1" }, other: { kind: "returns", java: "2" }, imports: [] } : null,
});
const report = (over: Partial<Report>): Report => ({
  verdict: "gaps", problem: null, tests: [{ name: "t", passed: true, message: null, passedBefore: null }], oldCodeNote: null,
  changedLines: [1, 2], codeLines: [1, 2], runLines: [1, 2], versions: [version(1, "noticed"), version(2, "missed"), version(3, "missed")],
  leftOut: 0, millis: 5, ...over,
});

describe("headline", () => {
  it("says that green tests and full coverage are not enough", () => {
    const h = headline(report({}));
    expect(h.title).toBe("Do not merge yet");
    expect(h.text).toBe("The test is green and runs every changed line. But 2 of 3 wrong versions of those lines pass too.");
  });
  it("does not claim full coverage when lines are not run", () => {
    expect(headline(report({ runLines: [1] })).text).toContain("runs 1 of 2 changed lines");
  });
  it("is only positive when every wrong version was tried and noticed", () => {
    expect(headline(report({ verdict: "ready", versions: [version(1, "noticed")] })).tone).toBe("good");
    for (const verdict of ["unfinished", "look", "empty", "red", "broken"] as const) {
      const problem = { where: "tests" as const, line: 3, message: "x" };
      expect(headline(report({ verdict, problem })).tone).not.toBe("good");
    }
  });
});

describe("headline at the edges", () => {
  it("says so when nothing changed", () => {
    expect(headline(report({ verdict: "empty", versions: [], changedLines: [], codeLines: [], runLines: [] })).title).toBe("Nothing changed");
  });
  it("does not blame the clock when versions were left out for size", () => {
    expect(headline(report({ verdict: "unfinished", leftOut: 3, versions: [version(1, "noticed")] })).text).not.toContain("time");
  });
  it("promises no more than what was tried", () => {
    expect(headline(report({ verdict: "ready", versions: [version(1, "noticed")] })).title).toBe("No blind spot found");
  });
  it("names the line of a compile error", () => {
    const problem = { where: "tests" as const, line: 3, message: "';' expected" };
    expect(headline(report({ verdict: "broken", problem })).text).toBe("Tests, line 3: ';' expected");
  });
});

describe("gaps", () => {
  it("goes to the next open one and wraps round", () => {
    const r = report({});
    expect(firstGap(r)?.id).toBe(2);
    expect(nextGap(r, 2)?.id).toBe(3);
    expect(nextGap(r, 3)?.id).toBe(2);
    expect(firstGap(report({ versions: [version(1, "noticed")] }))).toBeNull();
  });
  it("shows a limit that is one off before other mistakes", () => {
    const dropped = { ...version(1, "missed"), kind: "drop" };
    expect(firstGap(report({ versions: [dropped, version(2, "missed")] }))?.id).toBe(2);
  });
  it("prefers a gap with a call over one without", () => {
    const silent = { ...version(1, "missed"), gap: null };
    expect(firstGap(report({ versions: [silent, version(2, "missed")] }))?.id).toBe(2);
  });
  it("puts the other version at its exact place", () => {
    expect(applyVersion("if (a > 3) {", version(1, "missed"))).toBe("if (a >= 3) {");
  });
});
