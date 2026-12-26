import { expect, it } from "vitest";
import { advise, briefs, unchanged } from "../src/advice";
import { cause, current, slack, solve } from "../src/engine";
import { sample } from "../src/sample";
import { parse } from "../src/store";

it("does not call a free change of crew order 'no change'", () => {
  // With no money to spend, only the order of rooms inside each crew can change. That still saves money.
  const p = sample();
  p.levers = { move: false, air: false, crews: true, shift: false, hire: false };
  p.limit = 0;
  const { now, plan } = advise(p);
  expect(plan!.actions).toEqual([]);
  expect(plan!.total).toBeLessThan(now.total);
  expect(unchanged(now, plan!)).toBe(false);
  p.levers.crews = false;
  expect(unchanged(current(p), solve(p)!)).toBe(true);
});

it("says that the search stopped early instead of claiming that no plan exists", () => {
  // Nine equal rooms, all promised, every set late: far more cases than the search may try.
  const p = sample();
  const base = p.venues[0];
  p.venues = Array.from({ length: 9 }, (_, i) => ({ ...base, id: `R${i}`, name: `R${i}`, crew: ["Crew A", "Crew B", "Crew C"][i % 3], visit: 1 + Math.floor(i / 3), target: base.target + 45, hold: true }));
  const set = p.kits.filter((k) => k.venue === "Dallas");
  p.kits = p.venues.flatMap((v, i) => set.map((k) => ({ ...k, id: `${k.kind}-${i}`, venue: v.id, state: "factory" as const, date: p.today + i })));
  p.limit = null;
  const a = advise(p);
  expect(a.plan).toBeNull();
  expect(a.complete).toBe(false);
});

it("knows when no plan exists", () => {
  const p = sample();
  p.venues[0].hold = true;
  p.limit = 0;
  expect(advise(p)).toMatchObject({ plan: null, complete: true });
});

it("names the manuals as the cause when they hold the opening", () => {
  // Atlanta is installed by 9 Feb. Manuals on 20 Feb make it 8 days late, not its crew.
  const p = sample();
  p.venues[1].manuals = p.venues[1].target + 8;
  const now = current(p);
  expect(now.visits[1].late).toBe(8);
  expect(cause(p, now, "Atlanta")).toBe("the O&M manuals, issued on 20 Feb");
  expect(cause(p, now, "Dallas")).toContain("SEAT-01");
  expect(briefs(p, now)[1].text).toContain("The cause: the O&M manuals, issued on 20 Feb.");
});

it("does not promise a partner an opening ahead of a film that starts the same day", () => {
  const p = sample();
  p.venues[1].manuals = p.venues[1].target;
  expect(briefs(p, current(p))[1].text).toContain('Atlanta: opens Fri, 12 Feb 2027, in time for "The Long Orbit" on 12 Feb');
});

it("watches a Facility Impact drawing that is still to come", () => {
  const p = sample();
  p.venues[6].impact = p.today + 5;
  expect(slack(p, current(p)).map((w) => w.what)).toContain("São Paulo: Facility Impact drawing issued");
});

it("falls back to the sample when the saved copy is damaged", () => {
  const good = { program: sample(), sought: true };
  expect(parse(JSON.stringify(good))).toEqual(good);
  for (const part of ["rules", "levers", "kits", "today"] as const) {
    const bad = structuredClone(good) as { program: Partial<typeof good.program>; sought: boolean };
    delete bad.program[part];
    expect(parse(JSON.stringify(bad)), part).toBeNull();
  }
  expect(parse("")).toBeNull();
});
