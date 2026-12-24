import { describe, expect, it } from "vitest";
import { analyse } from "./analyse";
import { agree, carry, evaluate, makePlan } from "./plan";
import { NOT_OPENED, NOT_SENT, settings, START, studies } from "./fixtures";
import { dayOf } from "./dates";

const today = dayOf(START) + 28;
// 200 eligible. 50 mobiles never sent. 150 reach a reader: R1 opens 90 of 100, T1 opens 0 of 50. Used 90 = 45%.
const site = studies(
  [50, { ...NOT_SENT, description: "XR Chest mobile" }],
  [90, {}], [10, NOT_OPENED],
  [50, { ...NOT_OPENED, reader: "T1" }],
);
const plan = (change = {}, edits = {}) => makePlan(analyse(site, settings(change)), settings(change), edits);
const chosen = (p: ReturnType<typeof plan>) => p.chosen.map((f) => f.kind).sort();

describe("what each fix is worth", () => {
  it("passes recovered studies through the steps that still lose them", () => {
    const p = plan();
    // Routing: 50 mobiles, all read by R1, who opens 90%: 45 more, not 50. (90 + 45) / 200.
    expect(p.options.find((o) => o.fix.kind === "route")!.alone).toBeCloseTo(0.675);
    // Access: T1 comes up to the median of those who can open, 90%: 45 more.
    expect(p.options.find((o) => o.fix.kind === "access")!.alone).toBeCloseTo(0.675);
    expect(p.full).toBeCloseTo(0.9);
  });

  it("counts fixes together, not as a sum, when one feeds the other", () => {
    // The mobiles are read by T1, who opens nothing: routing alone is worth 0, both together 45 + 45.
    const list = site.map((s) => (s.description === "XR Chest mobile" ? { ...s, reader: "T1" } : s));
    const p = makePlan(analyse(list, settings()), settings(), {});
    expect(p.options.find((o) => o.fix.kind === "route")!.alone).toBeCloseTo(0.45);
    expect(p.full).toBeCloseTo(0.9);
  });

  it("does not send a reader who opened nothing in 50 chances to training", () => {
    expect(plan().options.map((o) => o.fix.kind)).not.toContain("training");
  });

  it("asks for a display change, not training, when nobody opens results", () => {
    const list = studies([30, {}], [70, NOT_OPENED], [15, { reader: "R2" }], [85, { ...NOT_OPENED, reader: "R2" }]);
    const p = makePlan(analyse(list, settings()), settings(), {});
    expect(p.options.map((o) => o.fix.kind)).toContain("display");
    expect(p.options.find((o) => o.fix.kind === "display")!.alone).toBeCloseTo(0.7);
    // Training can lift R2 only to the site's median (22.5%): (30 + 22.5) / 200.
    expect(p.options.find((o) => o.fix.kind === "training")!.alone).toBeCloseTo(0.2625);
  });

  it("credits faster results only for studies the promise would have saved", () => {
    // 20 results took 60 min and the report was signed at 30 min; 10 were signed after 4 min, sooner than promised.
    const t = (m: number) => ({ result: START + 60, opened: null, signed: START + m, acquired: START, sent: START + 1 });
    const list = studies([170, {}], [20, t(30)], [10, t(4)]);
    const p = makePlan(analyse(list, settings({ target: 0.99 })), settings({ target: 0.99 }), {});
    expect(p.options.find((o) => o.fix.kind === "speed")!.alone).toBeCloseTo(190 / 200);
  });
});

describe("choosing the plan", () => {
  it("takes the fewest days that reach the target", () => {
    const p = plan({ target: 0.6 });
    expect(p.verdict).toBe("reaches");
    expect(p.chosen).toHaveLength(1);
    expect(p.projected).toBeCloseTo(0.675);
  });

  it("takes both when one is not enough", () => {
    const p = plan({ target: 0.7 });
    expect(chosen(p)).toEqual(["access", "route"]);
    expect(p.projected).toBeCloseTo(0.9);
  });

  it("spends no days on a site that is already there", () => {
    const p = plan({ target: 0.4 });
    expect(p.verdict).toBe("already");
    expect(p.chosen).toEqual([]);
  });

  it("counts only the days a fix is live inside the measured window", () => {
    // Review 28 days from today, so the window is today to day 27. Routing lands on day 14: half the window.
    const p = plan({ reviewDay: today + 28, target: 0.95 }, { "not_opened:access": { ruledOut: true } });
    expect(p.projected).toBeCloseTo((0.45 + 0.675) / 2);
    expect(p.verdict).toBe("short");
  });

  it("moves a trust change out of the freeze, and leaves an account request alone", () => {
    const p = plan({ freezeFrom: today + 10, freezeTo: today + 30 });
    expect(p.options.find((o) => o.fix.kind === "route")!.lands).toBe(today + 31);
    expect(p.options.find((o) => o.fix.kind === "access")!.lands).toBe(today + 7);
  });

  it("gives the first review date that would pass when the agreed one cannot", () => {
    const p = plan({ reviewDay: today + 14, target: 0.7 });
    expect(p.verdict).toBe("short");
    // Both live from day 14 (90%), access from day 7 (67.5%), before that 45%. With all 28 days before review day r:
    // r = 22 covers days -6..21: 13 x 45 + 7 x 67.5 + 8 x 90 = 1777.5 (63.5%). r = 27: 8 x 45 + 7 x 67.5 + 13 x 90 = 2002.5 (71.5%).
    // r = 26: 9 x 45 + 7 x 67.5 + 12 x 90 = 1957.5 (69.9%).
    expect(p.firstPass).toBe(today + 27);
  });

  it("says when no date would pass", () => {
    const p = plan({ target: 0.95 });
    expect(p.verdict).toBe("short");
    expect(p.firstPass).toBeNull();
  });

  it("keeps to the days available and obeys a fix that is ruled out", () => {
    expect(plan({ daysAvailable: 0 }).chosen).toEqual([]);
    const p = plan({}, { "not_sent:description:XR Chest mobile": { ruledOut: true } });
    expect(chosen(p)).toEqual(["access"]);
  });
});

describe("checking a fix against a later log", () => {
  const p = plan();
  const later = (change: object, n = 40) => studies([n, { description: "XR Chest mobile", ...change }], [100, {}]);
  const verdict = (list: ReturnType<typeof later>) =>
    evaluate(p.options.map((o) => ({ fix: o.fix, lands: dayOf(START) })), list, settings())
      .find((c) => c.fix.kind === "route")!;

  it("calls it working, not working, or too early", () => {
    expect(verdict(later({})).verdict).toBe("worked");
    expect(verdict(later(NOT_SENT)).verdict).toBe("not_working");
    expect(verdict(later({}, 10)).verdict).toBe("too_early");
  });

  it("judges a first fix again once a second one has finished it", () => {
    const first = p.options.find((o) => o.fix.kind === "route")!.fix, day = dayOf(START);
    const list = studies([56, { description: "XR Chest mobile" }], [100, {}]).map((s) =>
      (s.description === "XR Chest mobile" && dayOf(s.acquired) < day + 10 ? { ...s, ...NOT_SENT } : s));
    const second = { ...first, id: "second" };
    expect(evaluate([{ fix: first, lands: day }], list, settings())[0].verdict).toBe("part");
    expect(evaluate([{ fix: first, lands: day }, { fix: second, lands: day + 10 }], list, settings())[0].verdict).toBe("worked");
  });

  it("names the part that was missed when a fix is half done", () => {
    const half = studies([30, { description: "XR Chest mobile", device: "MOB-1" }],
      [30, { ...NOT_SENT, description: "XR Chest mobile", device: "MOB-2" }], [100, {}]);
    const v = verdict(half);
    expect(v.verdict).toBe("part");
    expect(v.missed).toEqual({ dimension: "device", value: "MOB-2" });
  });
});

describe("agreeing a plan", () => {
  const p = plan(), route = p.options.find((o) => o.fix.kind === "route")!, access = p.options.find((o) => o.fix.kind === "access")!;
  const both = agree([], p, today - 1);

  it("drops an agreed fix that has not landed and is no longer in the plan, and keeps one that has", () => {
    expect(both.map((g) => g.fix.kind)).toEqual(["route", "access"]);
    const noAccess = plan({ target: 0.6 }, { [access.fix.id]: { ruledOut: true } });
    expect(agree(both, noAccess, today - 1).map((g) => g.fix.kind)).toEqual(["route"]);
    expect(agree(both, noAccess, access.lands).map((g) => g.fix.kind)).toEqual(["access", "route"]);
  });

  it("keeps the agreed date of a pending fix when a later log is loaded", () => {
    // Routing lands on day 14. A log that ends on day 9 makes day 10 the new today, so 4 days are left.
    expect(carry(both, today + 9)).toEqual({ [route.fix.id]: { leadDays: 4 } });
  });
});

it("says apart what every fix would bring and what the allowed ones bring", () => {
  const p = plan({ target: 0.8 }, { "not_opened:access": { ruledOut: true } });
  expect(p.full).toBeCloseTo(0.675);
  expect(p.fullAll).toBeCloseTo(0.9);
});

it("makes no plan from fewer than 100 studies", () => {
  const p = makePlan(analyse(studies([99, {}]), settings()), settings(), {});
  expect([p.verdict, p.chosen]).toEqual(["no_data", []]);
});
