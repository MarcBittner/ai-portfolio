import { describe, expect, it } from "vitest";
import type { Module, Report } from "./api";
import { headline, loudest, weekEnd } from "./words";

const m = (name: string, lost_days: number) => ({ name, lost_days }) as Module;
const report = (next: string | null, ...modules: Module[]) => ({ next, modules }) as Report;

describe("words", () => {
  it("says so when nothing can be cut", () => {
    expect(headline(report(null))).toBe("Cut nothing yet.");
    expect(headline(report("documents"))).toBe("Cut documents next.");
  });
  it("answers for the module that lost the most time, never for the advice itself", () => {
    expect(loudest(report("a", m("a", 30), m("b", 10), m("c", 20)))?.name).toBe("c");
    expect(loudest(report("a", m("a", 30), m("b", 0)))).toBeNull();
  });
  it("ends week 1 on its Friday", () => {
    expect(weekEnd("2026-03-02", 1)).toBe("6 Mar");
    expect(weekEnd("2026-03-02", 5)).toBe("3 Apr");
    expect(weekEnd("2026-03-02", null)).toBe("never");
  });
});
