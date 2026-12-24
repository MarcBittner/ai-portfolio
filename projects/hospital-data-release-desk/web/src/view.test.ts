import { describe, expect, it } from "vitest";
import type { Check, Finding } from "./types";
import { advice, headline, steps } from "./view";

const finding = (id: string, state: Finding["state"], kind: Finding["kind"]): Finding =>
  ({ id, state, kind, title: id, found: "", where: "", action: "", clause: null, signed: null });
const brief = (days: number, eligible: number | null, enough: boolean, why = "") => ({ days, eligible, enough, unknown: 0, why });
const check = (over: Partial<Check>) => ({
  state: "hold", findings: [finding("a", "open", "terraform"), finding("b", "met", null)], plan: brief(5, 47, true),
  best: brief(5, 47, true), is_best: true, smallest: 11, options: {}, ...over,
}) as Check;

describe("headline", () => {
  it("never says ready while a point is open or the input is broken", () => {
    expect(headline(check({}), null, null)).toEqual({ tone: "hold", text: "Do not release yet: 1 point breaks what was signed" });
    expect(headline(check({ findings: [] }), null, { where: "terms.yaml", message: "x" }).tone).toBe("hold");
    expect(headline(check({ findings: [] }), null, null).tone).toBe("ready");
  });
  it("puts a stopped release above a clean check", () => {
    const stopped = { status: "stopped" as const, checked: 9, survivors: [{ note: "n", type: "progress", found: [] }] };
    expect(headline(check({ findings: [] }), stopped, null).text).toContain("1 note may still");
  });
});

describe("advice", () => {
  it("says why a faster plan is not the recommended one", () => {
    const text = advice(check({ plan: brief(2, 0, false, "Only years left."), is_best: false }), 40);
    expect(text).toContain("Only years left.");
    expect(text).toContain("5 working days, 47 eligible");
  });
  it("names the quicker way it turned down", () => {
    const year = { ...brief(2, 0, false, "Intervals are lost."), id: "year", label: "Keep only the year", active: false, best: false };
    expect(advice(check({ options: { dates: [year] } }), 40)).toContain('"Keep only the year" would take 2 working days, but: Intervals');
  });
  it("does not print a small group", () => {
    expect(advice(check({ plan: brief(2, null, false), best: brief(2, null, false) }), 40)).toContain("a group under 11");
  });
});

it("groups open points only", () => {
  const s = steps([finding("a", "open", "terraform"), finding("b", "treated", "landing"), finding("c", "open", "paper")]);
  expect([s.terraform.length, s.paper.length, s.resend.length]).toEqual([1, 1, 0]);
});
