import { expect, test } from "vitest";
import { decisionNote, reason, verdict, whatChanged } from "./note";
import { best, changes, openings, stopped, whyNot, type Wish } from "./plan";
import { SAMPLE, START_WISH } from "./sample";
import { readSite } from "./site";

const site = readSite(SAMPLE).site!, at = (w: Partial<Wish> = {}) => { const wish = { ...START_WISH, ...w }; return { wish, plan: best(site, wish) }; };
const ids = (x: string) => site.fixes.findIndex((f) => f.name.startsWith(x));

test("the sample: 1 case on the door list, 0 on the network list, 15 on both", () => {
  expect(openings(site, [], "doors").map((o) => `${o.person} > ${o.thing}`)).toEqual(["Truck drivers > Line 2"]);
  expect(openings(site, [], "network")).toEqual([]);
  expect(openings(site, [])).toHaveLength(15);
});

test("the sample on day 21, by hand", () => {
  const { plan, wish } = at();
  // 14,000 + 7,000 + 4,000 + 1,800 + 5,500 + 38,000 = 70,300; the guard for 39 days is 6 weeks at 2,900 = 17,400
  // 220 x 6 s = 22, 4 x 120 s = 8, 150 x 2 s = 5, 40 x 20 s = 13.3: 48.3 minutes
  expect(plan).toMatchObject({ ok: true, stopgaps: [ids("Guard")], stopgapWeeks: 6, until: 60, cost: 87700, exact: true });
  expect(plan.ok && Math.round(plan.minutes * 10) / 10).toBe(48.3);
  expect(verdict(plan, wish)).toBe("Yes, on day 21, with 1 stopgap.");
  if (plan.ok) expect(openings(site, [...plan.keep.filter((i) => site.fixes[i].days <= 21), ...plan.stopgaps])).toEqual([]);
});

test("less line time: the two-door lock no longer fits, the guard stays for good", () => {
  const { plan } = at({ minutes: 40 });
  // 32,300 + 26 x 2,900 = 107,700; 22 + 8 + 5 + 40 x 5 s = 38.3 minutes
  expect(plan).toMatchObject({ ok: true, stopgaps: [], cost: 107700 });
  expect(plan.ok && Math.round(plan.minutes * 10) / 10).toBe(38.3);
});

test("a week earlier: the vendor's service line and the taped password still reach the drawings", () => {
  const { plan, wish } = at({ day: 14 });
  expect(plan).toMatchObject({ ok: false, earliest: 20 });
  expect(!plan.ok && plan.left?.route.map((r) => r.id)).toEqual(["D1", "N4", "D3", "N3", "N6"]);
  expect(reason(plan, wish)).toContain("first day that works is day 20");
});

test("too little line time is said in minutes", () => {
  const { plan, wish } = at({ minutes: 20 });
  expect(!plan.ok && plan.leastMinutes).toBeCloseTo(38.333, 2);
  expect(reason(plan, wish)).toContain("it takes 38.3 minutes of line time a shift. You allow 20.");
});

test("the note gives each owner a last day to order", () => {
  const { plan, wish } = at(), t = decisionNote(site, wish, plan, openings(site, []));
  expect(t).toContain("6 groups can reach something they are not cleared for, 15 cases in all"); // line staff reach the signing key, engineers the finished units
  expect(t).toContain("- Badge tap on each Line 2 screen. Order by day 3, in place on day 21. Supports 3.1.1, 3.5.1.");
  expect(t).toContain("- Two-door lock at the dock, one door opens at a time. Order today, in place on day 60, after the opening.");
  expect(t).toContain("STOPGAP: Guard at the roll-up door while trucks unload. From day 21 for 6 weeks, until day 60.");
  expect(changes(site, [ids("Roll-up")]).minutes).toBe(160);
});

test("a change is explained: what fell out, why, and what it costs", () => {
  const a = at(), b = at({ minutes: 40 }), c = at({ out: [ids("Two-door")] }), d = at({ day: 14 });
  // 107,700 - 87,700 = 20,000; 48.3 - 38.3 = 10 minutes
  expect(whatChanged(site, a.plan, b.plan, b.wish)).toBe("Out: Two-door lock at the dock, one door opens at a time. A complete plan with it takes at least 48.3 minutes a shift. You allow 40. In: Guard at the roll-up door while trucks unload, for good and no longer as a stopgap. Cost up $20,000, line time down 10 minutes.");
  expect(whatChanged(site, a.plan, c.plan, c.wish)).toContain("Out: Two-door lock at the dock, one door opens at a time. You ruled it out.");
  expect(whatChanged(site, a.plan, d.plan, d.wish)).toContain("Now there is none.");
  expect(whatChanged(site, a.plan, a.plan, a.wish)).toBe("Same fixes. Cost unchanged, line time unchanged.");
});

test("without a plan each fix says what is wrong with it: too late, too slow, or not enough", () => {
  const { plan, wish } = at({ day: 14, minutes: 40 }), why = (x: string) => whyNot(site, wish, plan, ids(x));
  expect(why("Drawing server")).toBe("Too late: in place on day 20 at the earliest.");
  expect(why("Roll-up")).toBe("It takes 160 minutes a shift. You allow 40.");
  expect(why("Guard")).toBe("Ready in time, but the fixes that are ready in time do not close everything within your limits.");
  const tight = at({ minutes: 20 });
  expect(whyNot(site, tight.wish, tight.plan, ids("Guard"))).toBe("Ready in time, but a complete plan takes at least 38.3 minutes a shift.");
});

test("a fix with no days to spare is ordered today", () => {
  const { plan, wish } = at({ day: 20 });
  expect(decisionNote(site, wish, plan, [])).toContain("- Drawing server only for the engineering network. Order today, in place on day 20.");
});

test("the vendor's line and the wall ports closed together stop the remote service, one alone does not", () => {
  const line = ids("End the vendor"), ports = ids("Lock the wall ports");
  expect([stopped(site, [line]), stopped(site, [ports])]).toEqual([[], []]);
  expect(stopped(site, [line, ports])).toEqual([{ person: "Machine vendor", place: "Remote machine service" }]);
});
