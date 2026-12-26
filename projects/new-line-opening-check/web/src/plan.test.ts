import { expect, test } from "vitest";
import { best, changes, dates, openings, stopped, whyNot, type Wish } from "./plan";
import { SAMPLE } from "./sample";
import { readSite } from "./site";

const site = readSite(`[people]
Staff | Key | Room; Net
Vendor | - | Room; Remote
Driver | - | Dock
[things]
Key
[ways]
D1 | doors | Front door | Outside | Room | Staff; Vendor | 120 | -
D2 | doors | Yard gate | Outside | Dock | Driver | 10 | -
D3 | doors | Roller door | Dock | Room | anyone | 30 | -
N1 | network | Wall port | Room | Net | anyone | 60 | -
N2 | network | Vendor line | Outside | Net | Vendor | 0 | -
N3 | network | Service | Net | Remote | Vendor | 0 | -
N4 | network | Label on the wall | Room | Password | anyone | 0 | -
N5 | network | Key server | Net | Key | anyone | 0 | Password
[fixes]
Guard | D3 | - | FSO | 2 | 0 | 1000 | 10 | -
Double door | D3 | - | FSO | 30 | 9000 | 0 | 20 | -
Port lock | N1 | Staff | CISO | 5 | 500 | 0 | 0 | -
End the vendor line | N2 | - | CISO | 1 | 0 | 0 | 0 | -
Own passwords | N5 | Staff | CISO | 20 | 3000 | 0 | 10 | -
Walk round | D3 | - | FSO | 1 | 0 | 0 | 600 | -`).site!;
const wish = (w: Partial<Wish> = {}): Wish => ({ day: 40, minutes: 60, weeks: 26, must: [], out: [], ...w });
const names = (ix: number[]) => ix.map((i) => site.fixes[i].name).sort();

test("a way in needs both lists: the password from the room, the line from outside", () => {
  const open = openings(site, []);
  expect(open.map((o) => `${o.person} > ${o.thing}`)).toEqual(["Vendor > Key", "Driver > Key"]);
  expect(open[1].route.map((w) => w.id)).toEqual(["D2", "D3", "N1", "N4", "N5"]);
  expect(openings(site, [], "doors")).toEqual([]);
  expect(openings(site, [], "network")).toEqual([]);
});

test("closing the wall port leaves the vendor line, and the route shows it", () => {
  expect(openings(site, [2])[0].route.map((w) => w.id)).toEqual(["D1", "N2", "N4", "N5"]);
});

test("a fix that stops somebody's work is not a fix", () => {
  expect(stopped(site, [3, 2])).toEqual([{ person: "Vendor", place: "Remote" }]);
  expect(stopped(site, [3])).toEqual([]);
});

test("with time enough: own passwords alone close it", () => {
  const p = best(site, wish());
  // 3,000 once; no guard, because the driver in the room still has no password of their own
  expect(p.ok && names(p.keep)).toEqual(["Own passwords"]);
  expect(p.ok && [p.cost, p.stopgaps, p.minutes]).toEqual([3000, [], 0]);
});

test("too early for the passwords: stopgaps until they come", () => {
  const p = best(site, wish({ day: 6 }));
  // The vendor holds line and password, so only own passwords help. They come on day 20.
  expect(p.ok).toBe(false);
  if (!p.ok) expect([p.earliest, p.leastMinutes]).toEqual([20, null]);
});

test("a stopgap costs only the weeks until the lasting fix is there", () => {
  const two = readSite(`[people]
Staff | Key | Room
Driver | - | Dock
[things]
Key
[ways]
D1 | doors | Yard | Outside | Dock | anyone | 0 | -
D2 | doors | Roller door | Dock | Room | anyone | 30 | -
N1 | network | Screen | Room | Key | anyone | 0 | -
[fixes]
Guard | D2 | Staff | FSO | 2 | 0 | 1000 | 10 | -
Double door | D2 | Staff | FSO | 30 | 9000 | 0 | 20 | -
Walk round | D2 | Staff | FSO | 1 | 0 | 0 | 600 | -`).site!;
  const at = (w: Partial<Wish>) => { const p = best(two, wish(w)); return p.ok ? { keep: p.keep, gap: p.stopgaps, cost: p.cost, minutes: p.minutes } : p; };
  // day 10: double door comes 20 days later, so 3 weeks of guard: 9,000 + 3,000. Guard for 26 weeks: 26,000.
  expect(at({ day: 10 })).toEqual({ keep: [1], gap: [0], cost: 12000, minutes: 10 });
  expect(at({ day: 30 })).toEqual({ keep: [1], gap: [], cost: 9000, minutes: 10 });
  // a line planned for 4 weeks only is cheaper with the guard; 30 x 10 s = 5 minutes
  expect(at({ day: 10, weeks: 4 })).toEqual({ keep: [0], gap: [], cost: 4000, minutes: 5 });
  // 30 x 600 s = 300 minutes: free of charge, if the line can give them up
  expect(at({ day: 10, minutes: 300 })).toEqual({ keep: [2], gap: [], cost: 0, minutes: 300 });
  // day 1: only the walk is there in time, and it takes 300 minutes
  expect(best(two, wish({ day: 1 }))).toMatchObject({ ok: false, leastMinutes: 300, earliest: 2 });
  expect(at({ day: 10, out: [1] })).toMatchObject({ keep: [0], cost: 26000 });
  expect(at({ day: 10, must: [0] })).toMatchObject({ keep: [0], cost: 26000 });
});

test("the plan is the cheapest of all plans, checked against each subset", () => {
  const s = readSite(SAMPLE).site!, w = wish({ day: 60, minutes: 45 });
  const n = s.fixes.length;
  let least = Infinity;
  const small = s.fixes.map((f, i) => i).filter((i) => s.fixes[i].days <= 60);
  for (let m = 0; m < 2 ** small.length; m++) {
    const set = small.filter((_, b) => m & (1 << b));
    const cost = set.reduce((c, i) => c + s.fixes[i].once + s.fixes[i].weekly * w.weeks, 0);
    if (cost >= least) continue;
    if (changes(s, set).minutes > w.minutes || openings(s, set).length || stopped(s, set).length) continue;
    least = cost;
  }
  const p = best(s, w);
  expect(n).toBeGreaterThan(12);
  expect(p.ok && p.cost).toBe(least);
}, 60000);

test("a fix that was left out has a reason", () => {
  const w = wish(), p = best(site, w);
  expect(whyNot(site, w, p, 3)).toBe("Not needed. It would add $0 and close nothing that is still open.");
  expect(whyNot(site, w, p, 2)).toContain("$500");
  expect(whyNot(site, { ...w, out: [2] }, p, 2)).toBe("You ruled it out.");
});

test("other dates: only days on which the answer changes", () => {
  const d = dates(site, wish({ day: 40 }));
  expect(d.map((x) => [x.day, x.plan.ok])).toEqual([[20, true], [40, true]]);
});
