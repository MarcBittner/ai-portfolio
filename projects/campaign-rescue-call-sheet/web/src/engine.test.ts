import { describe, expect, it } from "vitest";
import { addDays, addWorkdays, subWorkdays } from "./dates";
import { bestValue, evaluate, explainLane, forecast, hold, laneWindow, optimise, options, waitCost } from "./engine";
import { defaultRules } from "./rules";
import type { Campaign, Lane, Portfolio, Rules } from "./types";

const MONDAY = "2027-01-04";
const rules: Rules = defaultRules;

const lane = (id: string, over: Partial<Lane>): Lane => ({
  id, platform: id, work: "Paid", weeklySpend: 0, weeklyActions: 0, moneyOpen: 0, moneyBooked: 0,
  weeklyCeiling: 0, weeklyHours: 0, mustKeep: false, ...over,
});

/* Worked by hand. 28 days are left, the client takes 5 working days to approve and creators need 10 more.
   To date                                                20,000
   Instagram paid  (40,000 + 10,000 booked) / $2.50       20,000
   TikTok creators  8,000 / $1.00                          8,000
   Reddit           500 a week x 4 weeks x 1.25 lift       2,500
   Forecast                                               50,500 of 60,000 */
const film = (over: Partial<Campaign> = {}): Campaign => ({
  id: "film", name: "Film", client: "Studio", team: "A", goal: "ticket clicks", release: "2027-02-01",
  target: 60000, toDate: 20000, annualFee: 600000, approvalDays: 5, lateLift: 1.25, status: "green", viewsTrend: 40,
  lanes: [
    lane("ig", { weeklySpend: 10000, weeklyActions: 4000, moneyOpen: 40000, moneyBooked: 10000, weeklyCeiling: 15000 }),
    lane("tt", { work: "Creator", weeklySpend: 4000, weeklyActions: 4000, moneyOpen: 8000, weeklyCeiling: 12000 }),
    lane("rd", { work: "Community", weeklyActions: 500, weeklyHours: 10 }),
  ],
  ...over,
});

/* Lands far above its target and spends 20 hours a week on posts it no longer needs. */
const healthy = (over: Partial<Campaign> = {}): Campaign => ({
  ...film(), id: "ok", name: "Healthy", team: "B", toDate: 90000,
  lanes: [lane("x", { work: "Community", weeklyActions: 200, weeklyHours: 20 })], ...over,
});

const portfolio = (campaigns: Campaign[], hours: Record<string, number>): Portfolio => ({
  callDate: MONDAY, campaigns, rules, teams: Object.entries(hours).map(([name, freeHours]) => ({ name, freeHours })),
});

describe("working days", () => {
  it("steps over weekends in both directions", () => {
    expect(addWorkdays(MONDAY, 5)).toBe("2027-01-11");
    expect(addWorkdays(MONDAY, 15)).toBe("2027-01-25");
    expect(addWorkdays("2027-01-09", 1)).toBe("2027-01-11");
    expect(subWorkdays("2027-01-28", 15)).toBe("2027-01-07");
    expect(subWorkdays("2027-01-31", 0)).toBe("2027-01-29");
  });
});

describe("where a campaign lands", () => {
  it("adds what is done, what the money still buys and the unpaid pace", () => {
    expect(forecast(film(), MONDAY)).toBe(50500);
  });
  it("does not count money the platform cannot take before the date", () => {
    const c = film();
    c.lanes[0].weeklyCeiling = 10000; // 4 weeks take 40,000 of the 50,000: 16,000 clicks, not 20,000
    expect(forecast(c, MONDAY)).toBe(46500);
  });
  it("counts a lane with almost no results at the campaign's average cost, not at its own lucky one", () => {
    const c = film();
    Object.assign(c.lanes[1], { weeklySpend: 5, weeklyActions: 14 }); // 8,000 / $2.50 = 3,200, not 22,400
    expect(forecast(c, MONDAY)).toBe(45700);
  });
  it("is only what was reached once the date has passed", () => {
    expect(forecast(film({ release: MONDAY }), MONDAY)).toBe(20000);
  });
});

describe("the last day a decision still counts", () => {
  it("counts approval, making and days live back from the date", () => {
    // Live by Thu 28 Jan (4 days before 1 Feb), less 15 working days, is Thu 7 Jan.
    expect(laneWindow(film(), film().lanes[1], rules, MONDAY)).toEqual({ live: "2027-01-25", liveDays: 7, lastDay: "2027-01-07" });
  });
  it("closes a lane when the client answers more slowly", () => {
    const slow = film({ approvalDays: 9 }); // 19 working days: live Fri 29 Jan, 3 days before the date
    expect(laneWindow(slow, slow.lanes[1], rules, MONDAY).liveDays).toBe(3);
    expect(evaluate(slow, rules, MONDAY, ["tt"], []).moves).toEqual([]);
    expect(explainLane(slow, "tt", rules, MONDAY, hold(slow, MONDAY)).code).toBe("late");
  });
});

describe("moving money", () => {
  it("moves only what the better lane can take in the days it is live", () => {
    // Room: 12,000 for one live week, less 2,000 already planned in it = 10,000.
    // Buys 10,000 clicks, gives up 4,000: 6,000 closer. 600,000 x 6,000 / 60,000 = 60,000.
    const o = evaluate(film(), rules, MONDAY, ["tt"], []);
    expect(o.moves).toEqual([{ from: "ig", to: "tt", amount: 10000, gain: 6000 }]);
    expect(o.after).toBe(56500);
    expect(o.value).toBe(60000);
    expect(o.setupHours).toBe(28);
  });
  it("never moves booked money or money spent before the client says yes", () => {
    const c = film();
    c.lanes[1].weeklyCeiling = 1e6;
    c.target = 1e6;
    // 40,000 open, 7 of 28 days gone when the approval lands: 30,000. The 10,000 booked stays.
    expect(evaluate(c, rules, MONDAY, ["tt"], []).moves[0].amount).toBe(30000);
  });
  it("stops at the target", () => {
    // 1,500 short at 0.60 a dollar is 2,500 dollars.
    expect(evaluate(film({ target: 52000 }), rules, MONDAY, ["tt"], []).moves[0].amount).toBe(2500);
  });
  it("leaves money alone when the saving is under the house rule", () => {
    const c = film();
    c.lanes[1].weeklyActions = 1900; // $2.11 against $2.50 is 16% cheaper, not 20%
    expect(evaluate(c, rules, MONDAY, ["tt"], []).moves).toEqual([]);
    expect(explainLane(c, "tt", rules, MONDAY, hold(c, MONDAY)).code).toBe("dear");
  });
  it("does not trust a cheap lane with almost no results", () => {
    const c = film();
    Object.assign(c.lanes[1], { weeklySpend: 5, weeklyActions: 14 });
    expect(evaluate(c, rules, MONDAY, ["tt"], []).moves).toEqual([]);
    expect(explainLane(c, "tt", rules, MONDAY, hold(c, MONDAY)).code).toBe("unproven");
  });
  it("respects a lane the client insists on", () => {
    const c = film();
    c.lanes[0].mustKeep = true;
    expect(evaluate(c, rules, MONDAY, ["tt"], []).moves).toEqual([]);
  });
  it("uses money that could not be spent in time first, because giving it up costs nothing", () => {
    const c = film({ target: 1e6 });
    c.lanes[0].weeklyCeiling = 10000; // 10,000 of the 50,000 cannot be spent
    const o = evaluate(c, rules, MONDAY, ["tt"], []);
    expect(o.after - o.forecast).toBe(10000);
  });
});

describe("waiting a week", () => {
  it("costs the whole rescue when the lane closes in between", () => {
    expect(bestValue(film(), rules, MONDAY, 0)).toBe(60000);
    expect(bestValue(film(), rules, MONDAY, 7)).toBe(0);
    expect(waitCost(film(), rules, MONDAY)).toBe(60000);
  });
  it("costs nothing for a campaign that is on target", () => {
    expect(waitCost(healthy(), rules, MONDAY)).toBe(0);
  });
  it("costs nothing when it is already too late", () => {
    expect(waitCost(film({ approvalDays: 9 }), rules, MONDAY)).toBe(0);
  });
});

describe("team hours across the portfolio", () => {
  it("does the rescue with the team's own hours when they suffice", () => {
    const plan = optimise(portfolio([film(), healthy()], { A: 28, B: 0 }));
    expect(plan.choices.film.open).toEqual(["tt"]);
    expect(plan.teams.every((t) => t.lends === 0 && t.borrows === 0)).toBe(true);
  });
  it("stops unneeded work and lends the hours, losing a quarter to the handover", () => {
    // A is 13 short with 15 free. B frees 20, worth 15 after the handover. 13 / 0.75 = 17.33 lent.
    const plan = optimise(portfolio([film({ lanes: film().lanes.slice(0, 2) }), healthy()], { A: 15, B: 0 }));
    expect(plan.choices.film.open).toEqual(["tt"]);
    expect(plan.choices.ok.stop).toEqual(["x"]);
    expect(plan.teams[1].lends).toBeCloseTo(17.33, 2);
    expect(plan.teams[0].borrows).toBe(13);
  });
  it("gives the rescue up when the handover eats the difference", () => {
    // A has 12, so it is 16 short; the 20 freed are worth 15.
    const plan = optimise(portfolio([film({ lanes: film().lanes.slice(0, 2) }), healthy()], { A: 12, B: 0 }));
    expect(plan.choices.film.key).toBe("hold");
    expect(plan.choices.ok.key).toBe("hold");
  });
  it("does not stop work that would push a campaign under its target", () => {
    const tight = healthy({ toDate: 59500 }); // 59,500 + 200 x 4 x 1.25 = 60,500; without the posts 59,500
    expect(options(tight, rules, MONDAY).map((o) => o.key)).toEqual(["hold"]);
  });
  it("does not stop work that would push a campaign under its target when its fee is unknown", () => {
    // Without the posts it lands on 59,500 of 60,000. A fee of 0 makes every fee gap 0, not every loss harmless.
    const unpaid = healthy({ toDate: 59500, annualFee: 0 });
    expect(options(unpaid, rules, MONDAY).map((o) => o.key)).toEqual(["hold"]);
    const plan = optimise(portfolio([film({ lanes: film().lanes.slice(0, 2) }), unpaid], { A: 15, B: 0 }));
    expect(plan.choices.ok.stop).toEqual([]);
  });
  it("picks the larger fee gap when there are hours for one", () => {
    const small = film({ id: "small", annualFee: 200000 });
    const plan = optimise(portfolio([small, film()].map((c) => ({ ...c, lanes: c.lanes.slice(0, 2) })), { A: 30 }));
    expect(plan.choices.film.open).toEqual(["tt"]);
    expect(plan.choices.small.key).toBe("hold");
  });
  it("gives scarce hours to the window that closes, not to a larger gap that can wait", () => {
    // 84 days out the same lane can close the whole gap this Monday and next Monday:
    // 14,000 short at 0.60 a dollar is 23,400 dollars, of at least 33,333 that can move. It counts 203,000 x 25%.
    const later = film({ id: "later", annualFee: 900000, release: "2027-03-29", target: 62000 });
    const plan = optimise(portfolio([later, film()].map((c) => ({ ...c, lanes: c.lanes.slice(0, 2) })), { A: 30 }));
    expect(waitCost({ ...later, lanes: later.lanes.slice(0, 2) }, rules, MONDAY)).toBe(0);
    expect(options({ ...later, lanes: later.lanes.slice(0, 2) }, rules, MONDAY)[1].value).toBeGreaterThan(60000);
    expect(plan.choices.film.open).toEqual(["tt"]);
    expect(plan.choices.later.key).toBe("hold");
  });
  it("still fixes what can wait when hours are left", () => {
    const later = film({ release: "2027-03-29", target: 62000, annualFee: 900000 });
    expect(optimise(portfolio([later], { A: 30 })).choices.film.open).toEqual(["tt"]);
  });
  it("skips a rescue worth less than the hours it takes", () => {
    // 28 h x $150 = $4,200. A $30,000 fee closes $3,000.
    expect(optimise(portfolio([film({ annualFee: 30000 })], { A: 40 })).choices.film.key).toBe("hold");
  });
  it("matches a full search on random portfolios", () => {
    let seed = 7;
    const r = (n: number) => { seed = (seed * 48271) % 2147483647; return seed % n; };
    for (let round = 0; round < 150; round++) {
      const campaigns = [0, 1, 2, 3].map((i) => {
        const c = film({ id: `c${i}`, team: "ABC"[r(3)], target: 30000 + r(60000), annualFee: 50000 + r(800000), approvalDays: r(6) });
        c.lanes = [
          lane("p", { weeklySpend: 9000, weeklyActions: 1000 + r(6000), moneyOpen: r(60000), weeklyCeiling: 9000 + r(9000) }),
          lane("q", { work: "Creator", weeklySpend: 4000, weeklyActions: 1000 + r(6000), moneyOpen: r(9000), weeklyCeiling: 4000 + r(20000) }),
          lane("s", { work: "Content", weeklySpend: 4000, weeklyActions: 1000 + r(6000), moneyOpen: r(9000), weeklyCeiling: 4000 + r(20000) }),
          lane("z", { work: "Community", weeklyActions: r(900), weeklyHours: 4 + r(20) }),
        ];
        return c;
      });
      const p = portfolio(campaigns, { A: r(40), B: r(40), C: r(40) });
      const sets = campaigns.map((c) => options(c, rules, MONDAY));
      let best = -Infinity;
      for (const a of sets[0]) for (const b of sets[1]) for (const c of sets[2]) for (const d of sets[3]) {
        const pick = [a, b, c, d];
        let need = 0, spare = 0;
        for (const t of p.teams) {
          const left = t.freeHours - pick.reduce((s, o, i) => s + (campaigns[i].team === t.name ? o.setupHours - o.freedHours : 0), 0);
          if (left < 0) need -= left; else spare += left;
        }
        if (need <= spare * 0.75 + 1e-9) best = Math.max(best, pick.reduce((s, o) => s + o.score, 0));
      }
      const plan = optimise(p);
      expect(Object.values(plan.choices).reduce((s, o) => s + o.score, 0)).toBeCloseTo(best, 4);
      expect(plan.shortBy).toBe(0);
    }
  });
});

it("offers nothing for a campaign whose date has passed", () => {
  expect(options(film({ release: "2026-12-28" }), rules, MONDAY).map((o) => o.key)).toEqual(["hold"]);
});

describe("a choice the reader fixes", () => {
  it("keeps the fixed choice and plans the rest around it", () => {
    const plan = optimise(portfolio([film(), healthy()], { A: 28, B: 0 }), { film: "hold" });
    expect(plan.choices.film.key).toBe("hold");
  });
  it("says how many hours are missing when fixed choices do not fit", () => {
    const two = [film(), film({ id: "two" })].map((c) => ({ ...c, lanes: c.lanes.slice(0, 2) }));
    const plan = optimise(portfolio(two, { A: 40 }), { film: "tt/", two: "tt/" });
    expect(plan.shortBy).toBe(16);
    expect(plan.teams[0].short).toBe(16);
  });
  it("reports a fixed choice that dates have closed, and plans without it", () => {
    const plan = optimise(portfolio([film({ approvalDays: 9 })], { A: 40 }), { film: "tt/" });
    expect(plan.brokenPins).toEqual(["film"]);
    expect(plan.choices.film.key).toBe("hold");
  });
});

it("moves with the calendar", () => {
  const next = addDays(MONDAY, 364);
  expect(evaluate(film({ release: addDays("2027-02-01", 364) }), rules, next, ["tt"], []).value).toBe(60000);
});

it("plans the largest sheet it accepts without freezing the page", () => {
  const campaigns = Array.from({ length: 60 }, (_, i) => film({
    id: `c${i}`, annualFee: 100000 + i * 7919, target: 60000 + i * 997,
    lanes: [0, 1, 2, 3, 4, 5, 6].map((j) => lane(`l${j}`, j > 4
      ? { work: "Community", weeklyActions: 100 + i, weeklyHours: 3.5 + j + (i % 7) }
      : { work: (["Paid", "Creator", "Content"] as const)[j % 3], weeklySpend: 5000, weeklyActions: 1000 + j * 900 + i, moneyOpen: 20000, weeklyCeiling: 15000 })),
  }));
  const start = performance.now();
  const plan = optimise(portfolio(campaigns, { A: 200 }));
  expect(plan.shortBy).toBe(0);
  expect(performance.now() - start).toBeLessThan(3000);
});
