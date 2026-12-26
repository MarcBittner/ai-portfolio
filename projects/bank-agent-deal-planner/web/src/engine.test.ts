import { describe, expect, it } from "vitest";
import { ASSUMPTIONS, applyFix, biggestFirst, checkFlow, plan, solve, standing, wayIn } from "./engine";
import type { Deal, Step } from "./engine";

const step = (o: Partial<Step>): Step => ({ id: "s", label: "Step", channel: "sms", direction: "out", by: "system", job: "notify", consent: true, disclosed: true, person: true, fallback: true, ...o });
const deal = (id: string, o: Partial<Deal> = {}): Deal => ({
  id, name: id, region: "UK", market: "UK", value: 100_000, now: 20, helped: 30, hours: 10, decision: 2, start: 20,
  sponsor: true, risk: true, dated: true, flow: [step({ channel: "email" })], ...o,
});
const ids = (d: Deal, a = ASSUMPTIONS) => checkFlow(d, a).map((f) => f.rule);

describe("which work fits before its last useful week", () => {
  // 10 hours a week. A and B both must happen in week 1, so only one can. C may wait for week 2.
  const jobs = [{ id: "A", hours: 10, last: 1, worth: 100 }, { id: "B", hours: 10, last: 1, worth: 90 }, { id: "C", hours: 10, last: 2, worth: 80 }];
  it("keeps the better of two that collide and the one that can wait", () => {
    const r = solve(jobs, 10);
    expect(r.chosen.sort()).toEqual(["A", "C"]);
    expect(r.worth).toBe(180);
  });
  it("prefers two small ones over one big one when they add more", () => {
    const r = solve([{ id: "big", hours: 10, last: 1, worth: 60 }, { id: "s1", hours: 6, last: 1, worth: 50 }, { id: "s2", hours: 4, last: 1, worth: 45 }], 10);
    expect(r.chosen.sort()).toEqual(["s1", "s2"]);
  });
  it("spreads long work over weeks and never past its last one", () => {
    const r = solve([{ id: "long", hours: 15, last: 2, worth: 50 }, { id: "x", hours: 5, last: 1, worth: 10 }], 10);
    expect(r.weeks).toEqual({ x: { 1: 5 }, long: { 1: 5, 2: 10 } });
    expect(solve([{ id: "long", hours: 21, last: 2, worth: 50 }], 10).chosen).toEqual([]);
  });
  it("agrees with trying every combination", () => {
    let seed = 7;
    const rnd = (n: number) => (seed = (seed * 1103515245 + 12345) % 2147483648) % n;
    for (let round = 0; round < 60; round++) {
      const js = Array.from({ length: 8 }, (_, i) => ({ id: `${i}`, hours: 1 + rnd(12), last: 1 + rnd(4), worth: 1 + rnd(100) }));
      let best = 0;
      for (let m = 0; m < 256; m++) {
        const set = js.filter((_, i) => m & (1 << i));
        const fits = [1, 2, 3, 4].every((w) => set.filter((j) => j.last <= w).reduce((s, j) => s + j.hours, 0) <= 10 * w);
        if (fits) best = Math.max(best, set.reduce((s, j) => s + j.worth, 0));
      }
      expect(solve(js, 10).worth).toBe(best);
    }
  });
});

describe("what a bank's risk team would stop", () => {
  const us = (s: Partial<Step>) => ids(deal("d", { market: "US", flow: [step(s)] }));
  it("an AI voice that calls out in the US without recorded consent", () => {
    expect(us({ channel: "voice", by: "ai", consent: false })).toContain("ai_call");
    expect(us({ channel: "voice", by: "ai", consent: true })).not.toContain("ai_call");
    expect(us({ channel: "voice", by: "ai", consent: false, direction: "in" })).not.toContain("ai_call");
    expect(us({ channel: "voice", by: "person", consent: false })).not.toContain("ai_call");
  });
  it("a card number taken in a chat or by an AI voice, but not a payment page", () => {
    expect(us({ job: "card" })).toContain("card");
    expect(us({ job: "card", channel: "voice", by: "ai", direction: "in" })).toContain("card");
    expect(us({ job: "pay_page" })).not.toContain("card");
  });
  it("a payment approved by a text code alone in the UK and EU, not in the US", () => {
    const f = [step({ channel: "sms", job: "approve_payment" })];
    expect(ids(deal("d", { market: "EU", flow: f }))).toContain("sca");
    expect(ids(deal("d", { market: "UK", flow: f }))).toContain("sca");
    expect(ids(deal("d", { market: "US", flow: f }))).not.toContain("sca");
  });
  it("an AI in the EU that does not say so, and an AI that changes terms alone anywhere", () => {
    expect(ids(deal("d", { market: "EU", flow: [step({ by: "ai", disclosed: false })] }))).toContain("disclose");
    expect(us({ by: "ai", job: "change_terms", person: false })).toContain("alone");
    expect(us({ by: "ai", job: "change_terms", person: true })).not.toContain("alone");
  });
  it("an AI voice that sells without consent, in each market", () => {
    for (const market of ["US", "UK", "EU", "Other"] as const) {
      const d = (o: Partial<Step>) => deal("d", { market, flow: [step({ channel: "voice", by: "ai", job: "marketing", consent: false, ...o })] });
      expect(standing(d({}), ASSUMPTIONS).state).toBe("redraw");
      expect(ids(d({ consent: true }))).toEqual([]);
      expect(ids(d({ by: "person" }))).toEqual([]);
    }
  });
  it("counts US text registration once, as time and not as a stop", () => {
    const d = deal("d", { market: "US", flow: [step({ id: "a" }), step({ id: "b" })] });
    expect(ids(d)).toEqual(["register"]);
    expect(standing(d, ASSUMPTIONS).state).toBe("open");
  });
});

describe("each fix clears its own finding", () => {
  it.each([
    ["ai_call", { market: "US", flow: [step({ channel: "voice", by: "ai", consent: false })] }],
    ["marketing", { market: "UK", flow: [step({ job: "marketing", consent: false })] }],
    ["card", { market: "US", flow: [step({ job: "card", by: "ai" })] }],
    ["sca", { market: "EU", flow: [step({ job: "approve_payment" })] }],
    ["disclose", { market: "EU", flow: [step({ by: "ai", disclosed: false })] }],
    ["alone", { market: "US", flow: [step({ by: "ai", job: "change_terms", person: false })] }],
    ["reach", { market: "UK", flow: [step({ channel: "rcs", fallback: false })] }],
  ] as [string, Partial<Deal>][])("%s", (rule, o) => {
    const d = deal("d", o);
    const f = checkFlow(d, ASSUMPTIONS).find((x) => x.rule === rule)!;
    expect(f.kind).toBe("stop");
    expect(f.fixes.length).toBeGreaterThan(0);
    for (const fix of f.fixes) {
      const after = checkFlow(applyFix(d, fix.id, f.step), ASSUMPTIONS);
      expect(after.filter((x) => x.kind === "stop").map((x) => x.rule)).toEqual([]);
    }
  });
});

describe("the step after a fix", () => {
  it("no longer says what the fix took away", () => {
    const after = (fix: string, label: string) => applyFix(deal("d", { flow: [step({ label })] }), fix, "s").flow.map((s) => s.label);
    expect(after("pay_page", "AI takes the card number")).toEqual(["Link to the payment page"]);
    expect(after("app", "Customer approves with a code")).toEqual(["Customer approves in the bank app"]);
    expect(after("person", "AI agrees a plan")).toEqual(["AI agrees a plan, a person confirms"]);
    expect(after("call_in", "AI calls about the payment")).toEqual(["Text with the number to call", "AI answers when the customer calls"]);
  });
});

describe("standing of a deal", () => {
  it("counts the lift only as far as it is backed by facts", () => {
    // $100,000 x (30% - 20%) = $10,000. Two of three facts: $6,667
    expect(standing(deal("d"), ASSUMPTIONS).worth).toBeCloseTo(10_000);
    expect(standing(deal("d", { risk: false }), ASSUMPTIONS).worth).toBeCloseTo(6_666.67, 1);
    expect(standing(deal("d", { helped: 10 }), ASSUMPTIONS).worth).toBe(0);
  });
  it("gives a design that would be stopped nothing", () => {
    const s = standing(deal("d", { market: "US", flow: [step({ job: "card" })] }), ASSUMPTIONS);
    expect([s.state, s.worth]).toEqual(["redraw", 0]);
  });
  it("sees a promised start that the paperwork cannot meet", () => {
    // text registration is set to 3 weeks
    const d = deal("d", { market: "US", flow: [step({})], start: 2 });
    expect(standing(d, ASSUMPTIONS).state).toBe("date");
    expect(standing({ ...d, start: 3 }, ASSUMPTIONS).state).toBe("open");
  });
  it("needs a full week between the help and the decision", () => {
    expect(standing(deal("d", { decision: 1 }), ASSUMPTIONS).state).toBe("late");
    expect(standing(deal("d", { decision: 4 }), ASSUMPTIONS).last).toBe(3);
  });
});

describe("what would get a deal into the plan", () => {
  const a = deal("a", { value: 300_000 });
  it("names the missing fact that is enough on its own, and who it pushes out", () => {
    const b = deal("b", { value: 400_000, sponsor: false, risk: false });
    // a adds 30,000. b adds 13,333 with one fact, 26,667 with two, 40,000 with three: no single fact is enough
    expect(wayIn([a, b], "b", 10, ASSUMPTIONS).filter((w) => w.kind === "fact")).toEqual([]);
    const c = { ...b, sponsor: true }; // 26,667 now, 40,000 with the last fact
    const w = wayIn([a, c], "b", 10, ASSUMPTIONS).find((x) => x.kind === "fact")!;
    expect(w.text).toContain("risk team");
    expect(w.out).toEqual(["a"]);
  });
  it("finds the largest smaller ask that fits", () => {
    const s = deal("s", { value: 50_000, hours: 8 });
    const small = { ...a, hours: 6 };
    const w = wayIn([small, s], "s", 10, ASSUMPTIONS).find((x) => x.kind === "hours")!;
    expect(w.hours).toBe(4);
    expect(w.out).toEqual([]);
  });
  it("never asks for more hours a week than the page accepts", () => {
    const big = deal("big", { hours: 80 }), other = deal("other", { hours: 10, value: 50_000 });
    expect(wayIn([big, other], "other", 80, ASSUMPTIONS).filter((w) => w.kind === "capacity")).toEqual([]);
    expect(wayIn([big, other], "other", 70, ASSUMPTIONS).filter((w) => w.kind === "capacity")).toEqual([]);
  });
  it("offers the redraw when the design is the reason", () => {
    const d = deal("d", { market: "US", value: 900_000, flow: [step({ job: "card" })] });
    expect(wayIn([a, d], "d", 10, ASSUMPTIONS)[0].kind).toBe("redraw");
  });
});

describe("the plan against biggest deal first", () => {
  it("gives no credit for hours spent on a design that will be stopped", () => {
    const big = deal("big", { market: "US", value: 900_000, flow: [step({ job: "card" })] });
    const small = deal("small");
    const p = plan([big, small], 10, ASSUMPTIONS);
    expect(p.chosen).toEqual(["small"]);
    const g = biggestFirst([big, small], 10, ASSUMPTIONS);
    expect([g.chosen, g.worth, g.wasted]).toEqual([["big"], 0, 10]);
    expect(p.worth).toBeCloseTo(10_000);
  });
});

describe("a full list", () => {
  it("answers for 40 deals fast enough to type", () => {
    const many = Array.from({ length: 40 }, (_, i) => deal(`d${i}`, { hours: 20 + i, value: 100_000 + i * 7_000, decision: 2 + (i % 25) }));
    const start = performance.now();
    for (const d of many) wayIn(many, d.id, 40, ASSUMPTIONS);
    expect(performance.now() - start).toBeLessThan(3_000);
  });
});
