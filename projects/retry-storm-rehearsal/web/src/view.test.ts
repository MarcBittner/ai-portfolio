import { describe, expect, it } from "vitest";
import { about, back, clock, diff, failure, span } from "./view";
import type { Case } from "./types";

describe("words and numbers", () => {
  it("writes times the way an incident log does", () => {
    expect(clock(55)).toBe("0:55");
    expect(clock(175)).toBe("2:55");
    expect(span(45)).toBe("45 s");
    expect(span(150)).toBe("2.5 min");
  });
  it("does not claim more figures than a replay has", () => {
    expect(about(7838)).toBe("7,840");
    expect(about(0)).toBe("0");
  });
  it("says when it is back", () => {
    expect(back({ recovered: false, recovery_s: null }, "later")).toBe("Stays down");
    expect(back({ recovered: true, recovery_s: 0 }, "later")).toBe("Back at once");
    expect(back({ recovered: true, recovery_s: 20 }, "later")).toBe("Back 20 s later");
  });
  it("names the failure", () => {
    const c = { trigger: { kind: "pods", factor: 2, seconds: 30 } } as Case;
    expect(failure(c, "quota-api")).toBe("2 quota-api pods lost");
  });
});

describe("diff", () => {
  it("shows the changed lines with two around them", () => {
    const d = diff("a\nb\nc\nd\ne\nf", "a\nb\nc\nX\ne\nf");
    expect(d.map((l) => l.mark + l.text)).toEqual([" b", " c", "-d", "+X", " e", " f"]);
  });
  it("marks the gap between two changes", () => {
    const d = diff("1\na\nb\nc\nd\ne\nf\ng\n2", "x\na\nb\nc\nd\ne\nf\ng\ny");
    expect(d.filter((l) => l.mark === "…")).toHaveLength(1);
  });
  it("handles added text at the end and no change", () => {
    expect(diff("a", "a\nb").map((l) => l.mark + l.text)).toEqual([" a", "+b"]);
    expect(diff("a", "a")).toEqual([]);
  });
});
