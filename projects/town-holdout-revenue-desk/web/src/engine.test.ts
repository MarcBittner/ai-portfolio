import { describe, expect, it } from "vitest";
import { addRows, analyse, checkScope, splitMoney } from "./engine";
import { reasons } from "./words";
import type { Change, Dataset, Job, Row, Rules, Town } from "./types";

const change: Change = { id: "t", name: "Test", product: "listing", billing: "monthly", offerPrice: null, firstMonth: "2026-08", runCost: 0, ask: "ship" };
const rules: Rules = { confidence: 90, networkTowns: 100, minWin: 0, fullAt: 80, unreadMax: 15, cardPercent: 0, cardFixed: 0, disputeFee: 0 };

interface Life { town: string; name: string; job?: Job | "blank"; product?: string; pays: number[] }
const SAY: Record<Job, string> = { date: "sell tickets for our concert", steady: "steady calls all year", news: "tell people we moved" };

/** pays[i] is what a business pays in July, August, September, ... A negative number is a refund. */
function make(pairs: { fill?: number; change: Omit<Life, "town">[]; holdout: Omit<Life, "town">[] }[], over: Partial<Change> = {}): Dataset {
  const towns: Town[] = [], rows: Row[] = [], answers: Record<string, string> = {};
  pairs.forEach((p, i) => (["change", "holdout"] as const).forEach((arm) => {
    const town = `${arm}-${i}`;
    towns.push({ town, pair: `p${i}`, arm, fill: p.fill ?? null });
    p[arm].forEach((life) => {
      const business = `${town}-${life.name}`;
      if (life.job) answers[business] = life.job === "blank" ? "" : SAY[life.job];
      life.pays.forEach((amount, m) => {
        if (amount) rows.push({ id: `${business}-${m}`, date: `2026-${String(7 + m).padStart(2, "0")}-28`, town, business, product: life.product ?? "listing", type: amount > 0 ? "charge" : "refund", cents: Math.abs(amount) * 100 });
      });
    });
  }));
  return { change: { ...change, ...over }, towns, rows, answers };
}

const six = <T,>(f: (i: number) => T) => Array.from({ length: 6 }, (_, i) => f(i));
const steadyTown = [{ name: "old", pays: [10, 10, 10] }];

// Holdout town: $10 in July, August and September. A year is 10 + 10 + 10 x 10 = 120, less 12 x 10 before = 0.
// Change town: the same buyer leaves in September, a new one pays $30 once in August.
// A year is 40 + 0 + 10 x 0 = 40, less 12 x 10 before = -80 a town. 100 towns: -$8,000.
const crowdedOut = make(six(() => ({ change: [{ name: "old", pays: [10, 10, 0] }, { name: "new", pays: [0, 30, 0] }], holdout: steadyTown })));

describe("money kept against the holdout", () => {
  it("turns a signup win into the loss it is", () => {
    const a = analyse(crowdedOut, rules, {});
    // One extra buyer a town in two months is 50 a month in 100 towns. The holdout had none, so there is no percentage.
    expect(a.signups).toEqual({ perMonth: 50, percent: null });
    expect(a.whole.mean).toBeCloseTo(-8000, 6);
    expect(a.call.kind).toBe("stop");
  });

  it("explains the gap in parts that add up to the money kept", () => {
    const a = analyse(crowdedOut, rules, {});
    expect(a.parts.newBuyers).toBeCloseTo(3000, 6); // $30 x 100
    expect(a.parts.existing).toBeCloseTo(-11000, 6); // the old buyer: 10 + 0 + 0 - 12 x 10 = -110, x 100
    expect(Object.values(a.parts).reduce((x, y) => x + y)).toBeCloseTo(a.whole.mean, 6);
  });

  it("splits any rollout into parts that add up to its price", () => {
    const a = analyse(crowdedOut, rules, {});
    const scope = { towns: "all" as const, jobs: ["unread" as const] };
    expect(Object.values(splitMoney(a, scope)).reduce((x, y) => x + y)).toBeCloseTo(checkScope(a, scope).mean, 6);
  });

  it("counts money moved from another product as moved, not won", () => {
    // The new listing buyer paid $20 a month for events before and stopped.
    const a = analyse(make(six(() => ({
      change: [{ name: "b", product: "event", pays: [20, 0, 0] }, { name: "b", pays: [0, 30, 30] }],
      holdout: [{ name: "b", product: "event", pays: [20, 20, 20] }],
    }))), rules, {});
    expect(a.parts.otherProducts).toBeCloseTo(-24000, 6); // -$20 x 12 x 100
    expect(a.parts.existing).toBeCloseTo(36000, 6);
    expect(a.parts.newBuyers).toBe(0);
    expect(a.whole.mean).toBeCloseTo(12000, 6);
  });

  it("takes card fees, dispute fees and running cost off", () => {
    const d = make(six(() => ({ change: [{ name: "n", pays: [0, 100, 100] }], holdout: [{ name: "x", product: "event", pays: [1, 1, 1] }] })), { runCost: 7 });
    // $100 less 3% and $0.50 is $96.50 a month; the holdout's $1 buyer nets out before and after. Less $7 to run.
    const a = analyse(d, { ...rules, cardPercent: 3, cardFixed: 0.5 }, {});
    expect(a.whole.mean).toBeCloseTo((96.5 - 7) * 12 * 100, 4);
  });
});

describe("where it works", () => {
  const good = [{ name: "n", job: "steady" as Job, pays: [0, 30, 30] }, { name: "old", job: "steady" as Job, pays: [10, 10, 10] }];
  const bad = [{ name: "n", job: "date" as Job, pays: [0, 5, 0] }, { name: "old", job: "date" as Job, pays: [40, 40, 0] }];
  const hold = (job: Job, m: number) => [{ name: "old", job, pays: [m, m, m] }];

  it("ships only in towns with room when the full ones lose", () => {
    const d = make([...six(() => ({ fill: 40, change: good, holdout: hold("steady", 10) })), ...six(() => ({ fill: 95, change: bad, holdout: hold("date", 40) }))]);
    const a = analyse(d, rules, {});
    expect(a.rooms.room.state).toBe("win");
    expect(a.rooms.full.state).toBe("loss");
    expect(a.call).toMatchObject({ kind: "ship-part", scope: { towns: "room" } });
    // $30 x 12 = $360 a town. Half the pairs have room, so 50 of 100 towns: $18,000.
    expect(a.call.value).toBeCloseTo(18000, 6);
    // Moving the line for "full" above 95% leaves no full towns to tell apart.
    expect(analyse(d, { ...rules, fullAt: 99 }, {}).rooms.full.state).toBe("thin");
  });

  it("charges the whole running cost to a rollout that leaves some buyers out", () => {
    const d = (runCost: number) => make(six(() => ({ change: [...good, { name: "n2", job: "news" as Job, pays: [0, 30, 30] }], holdout: hold("steady", 10) })), { runCost });
    const steady = { towns: "all" as const, jobs: ["steady" as const] };
    // $360 a year from the new steady buyer, less 12 x $20, in 100 towns.
    expect(checkScope(analyse(d(20), rules, {}), steady).mean).toBeCloseTo(12000, 6);
    // A fixed cost says nothing about which buyers lose money.
    expect(analyse(d(500), rules, {}).call).toMatchObject({ kind: "stop", losing: [] });
  });

  it("gives the same money whether it is split by job or not", () => {
    const d = make(six((i) => ({ change: [...good, ...bad.map((b) => ({ ...b, name: b.name + "2" }))], holdout: [...hold("steady", 10), { name: "old2", job: "date" as Job, pays: [40, 40, 40 + i] }] })), { runCost: 3 });
    const a = analyse(d, rules, {});
    const sum = Object.values(a.jobs).reduce((x, j) => x + j.mean, 0) + a.parts.running;
    expect(sum).toBeCloseTo(a.whole.mean, 6);
    expect(a.jobs.steady.state).toBe("win");
    expect(a.jobs.date.state).toBe("loss");
    expect(a.call.scope.jobs).not.toContain("date");
  });

  it("keeps the job split shut until enough answers are read, then opens it", () => {
    const d = make(six(() => ({ change: [...good.slice(1), { name: "n", job: "blank" as const, pays: [0, 30, 30] }], holdout: hold("steady", 10) })));
    const shut = analyse(d, rules, {});
    expect(shut.unreadShare).toBeCloseTo(0.6, 6); // $360 of $600 charged in both arms since the start
    expect(shut.jobsOpen).toBe(false);
    const read = Object.fromEntries(six((i) => [`change-${i}-n`, "news" as Job]));
    expect(analyse(d, rules, read).jobsOpen).toBe(true);
  });

  it("holds each part to a higher bar than the whole", () => {
    const d = make(six(() => ({ fill: 40, change: good, holdout: hold("steady", 10) })));
    expect(analyse(d, rules, {}).partConfidence).toBeCloseTo(98, 6); // five parts share the 10%
  });

  it("prices a scope a person picks", () => {
    const d = make([...six(() => ({ fill: 40, change: good, holdout: hold("steady", 10) })), ...six(() => ({ fill: 95, change: bad, holdout: hold("date", 40) }))]);
    expect(checkScope(analyse(d, rules, {}), { towns: "full", jobs: "all" }).mean).toBeLessThan(0);
    expect(checkScope(analyse(d, rules, {}), { towns: "all", jobs: [] }).state).toBe("thin");
  });
});

describe("when the call must wait", () => {
  const noisy = (over: Partial<Rules> = {}) => analyse(make(six((i) => ({ change: [{ name: "n", pays: [0, i % 2 ? 30 : 2, i % 2 ? 30 : 2] }, ...steadyTown], holdout: [...steadyTown, { name: "m", pays: [0, i % 2 ? 1 : 25, i % 2 ? 1 : 25] }] }))), { ...rules, ...over }, {});

  it("keeps testing an open result and says how many pairs it takes", () => {
    const a = noisy({ minWin: 20000 });
    expect(a.call.kind).toBe("keep-testing");
    expect(a.call.pairsNeeded).toBeGreaterThan(6);
  });

  it("says so when the whole network is too small to settle it", () => {
    expect(noisy({ minWin: 1000 }).call.kind).toBe("cannot-tell");
  });

  it("stops when even the best case is too small to matter", () => {
    expect(noisy({ minWin: 10_000_000 }).call.kind).toBe("stop");
  });

  // Every town gains $30 x 12, but by a different amount: 100 towns make about $36,000 and the range runs either side of it.
  const uneven = (minWin: number) => {
    const d = make(six((i) => ({ fill: 40, change: [{ name: "n", pays: [0, 25 + 2 * i, 25 + 2 * i] }, ...steadyTown], holdout: steadyTown })));
    return analyse(d, { ...rules, minWin }, {});
  };

  it("does not ship a sure win whose best estimate is under the smallest win worth shipping", () => {
    expect(uneven(30000)).toMatchObject({ whole: { state: "win" }, call: { kind: "ship" } });
    const a = uneven(38000);
    expect(a.whole.mean).toBeCloseTo(36000, 6);
    expect(a.whole.hi).toBeGreaterThan(38000);
    expect(a.call.kind).toBe("keep-testing");
    expect(reasons(a, change, { ...rules, minWin: 38000 }).join(" ")).toContain("It makes money, but the best estimate of $36k is under the $38k you call worth shipping");
  });

  it("raising the running cost flips a ship to a stop", () => {
    const d = (runCost: number) => make(six(() => ({ change: [{ name: "n", pays: [0, 30, 30] }, ...steadyTown], holdout: steadyTown })), { runCost });
    expect(analyse(d(2), rules, {}).call.kind).toBe("ship");
    expect(analyse(d(40), rules, {}).call.kind).toBe("stop");
  });
});

it("names the part that is proven to lose even while the rest is still open", () => {
  const old = (m: number) => [{ name: "old", pays: [m, m, m] }];
  const d = make([
    ...six((i) => ({ fill: 40, change: [{ name: "n", pays: [0, i % 2 ? 40 : 0, i % 2 ? 40 : 0] }, ...old(10)], holdout: [...old(10), { name: "m", pays: [0, i % 2 ? 0 : 20, i % 2 ? 0 : 20] }] })),
    ...six(() => ({ fill: 95, change: [{ name: "old", pays: [10, 10, 2] }], holdout: old(10) })),
  ]);
  const a = analyse(d, { ...rules, minWin: 6000 }, {});
  expect(a.call.losing).toEqual(["full"]);
  expect(a.call.kind).not.toBe("ship");
});

describe("billing files that would mislead", () => {
  // Per town: ten buyers at $10 in each month. In July and August one of them is refunded in every town.
  const town = [...Array.from({ length: 10 }, (_, k) => ({ name: `b${k}`, pays: [10, 10, 10] })), { name: "r", pays: [-10, -10, 0] }];
  const holed = make(six(() => ({ change: town, holdout: town })));
  const late: Row[] = holed.towns.map((t) => ({ id: `${t.town}-late`, date: "2026-09-28", town: t.town, business: `${t.town}-r`, product: "listing", type: "refund", cents: 1000 }));

  it("makes no call while the last month's refunds are missing, and calls once they are loaded", () => {
    // 24 refunds on 240 charges in July and August, so 12 were due on September's 120 charges.
    const a = analyse(holed, rules, {});
    expect(a.call.kind).toBe("no-call");
    expect(a.faults[0]).toMatchObject({ code: "refund-gap", blocks: true });
    expect(a.faults[0].text).toContain("12");
    const fixed = addRows(holed, late);
    expect(fixed.added).toBe(12);
    expect(analyse(fixed.data, rules, {}).call.kind).not.toBe("no-call");
    expect(addRows(fixed.data, late)).toMatchObject({ added: 0, repeated: 12 });
  });

  it("refuses a late file that contradicts a row it already has", () => {
    const wrong = [{ ...holed.rows[0], cents: 999 }];
    expect(() => addRows(holed, wrong)).toThrow(/different/);
  });

  it("leaves out a pair whose holdout town was charged the offer price", () => {
    const d = make(Array.from({ length: 7 }, (_, i) => ({ change: [{ name: "n", pays: [0, 9, 30] }], holdout: i === 3 ? [{ name: "n", pays: [0, 9, 30] }] : steadyTown })), { offerPrice: 9 });
    const a = analyse(d, rules, {});
    expect(a.whole.pairs).toBe(6);
    expect(a.faults.find((f) => f.code === "leak")).toMatchObject({ blocks: false });
  });

  it("makes no call when the offer leaked into more than a fifth of the pairs", () => {
    const d = make(Array.from({ length: 10 }, (_, i) => ({ change: [{ name: "n", pays: [0, 9, 30] }], holdout: i < 3 ? [{ name: "n", pays: [0, 9, 30] }] : steadyTown })), { offerPrice: 9 });
    expect(analyse(d, rules, {}).call.kind).toBe("no-call");
  });

  it("leaves out a last month that is only half billed", () => {
    const d = make(six(() => ({ change: [{ name: "n", pays: [0, 30, 30] }], holdout: steadyTown })));
    const rows = d.rows.map((r) => (r.date.startsWith("2026-09") ? { ...r, date: "2026-09-12" } : r));
    const a = analyse({ ...d, rows }, rules, {});
    expect(a.testMonths).toEqual(["2026-08"]);
    expect(a.faults.some((f) => f.code === "part-month")).toBe(true);
  });

  it("makes no call on too few pairs or on no billing at all", () => {
    const d = make([{ change: steadyTown, holdout: steadyTown }]);
    expect(analyse(d, rules, {}).call.kind).toBe("no-call");
    expect(analyse({ ...d, rows: [] }, rules, {}).call.kind).toBe("no-call");
  });
});
