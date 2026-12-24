import { describe, expect, it } from "vitest";
import { analyse, tQuantile95, totals } from "./rules";
import type { Claim, Row } from "./types";

const STANDARD = { share: 25, weeks: 3 };

const claim = (over: Partial<Claim> = {}): Claim => ({
  task: "Letters", team: "Service", claim: "Letter skill", hours: 40, start: 3, connector: "none", ...over,
});

/** Two weeks before the start, then weeks 3 to 6. Ten items a week. */
function person(name: string, before: number, now: number, ai: number[], returned = 0, task = "Letters"): Row[] {
  return [1, 2, 3, 4, 5, 6].map((week) => ({
    task, person: name, week, items: 10, minutes: 10 * (week < 3 ? before : now),
    returned: week < 3 ? 0 : returned, ai: week < 3 ? 0 : ai[week - 3],
  }));
}
const ON = [8, 8, 8, 8];
const OFF = [0, 0, 0, 0];
const five = (f: (i: number) => Row[]) => [0, 1, 2, 3, 4].flatMap(f);

describe("what holds up", () => {
  it("takes off the speed-up that people without AI had too", () => {
    // users 20 -> 12 min, others 20 -> 18 min: 8 - 2 = 6 min on 200 items = 20 h
    const rows = [...five((i) => person(`u${i}`, 20, 12, ON)), ...five((i) => person(`n${i}`, 20, 18, OFF))];
    const [f] = analyse([claim()], rows, STANDARD);
    expect(f.perItem).toBeCloseTo(6);
    expect(f.holds).toBe(20);
    expect(f.verdict).toBe("proven");
    // 40 claimed; the log shows 26.7; 6.7 of it is common to all
    expect(f.bridge.map((s) => s.hours)).toEqual([40, -13, -7, 0, 20]);
  });

  it("reads returned work as time spent for nothing", () => {
    // 2 of 10 items come back: 120 min for 8 good items = 15 min; (20 - 15) - 2 = 3 min on 160 items = 8 h
    const rows = [...five((i) => person(`u${i}`, 20, 12, ON, 2)), ...five((i) => person(`n${i}`, 20, 18, OFF))];
    const [f] = analyse([claim()], rows, STANDARD);
    expect(f.perItem).toBeCloseTo(3);
    expect(f.holds).toBe(8);
    expect(f.goodItems).toBe(160);
  });

  it("calls it a cost when returns eat more than the speed", () => {
    // 5 of 10 come back: 24 min per good item, others 18: (20 - 24) - (20 - 18) = -6 min on 100 items = -10 h
    const rows = [...five((i) => person(`u${i}`, 20, 12, ON, 5)), ...five((i) => person(`n${i}`, 20, 18, OFF))];
    const [f] = analyse([claim()], rows, STANDARD);
    expect(f.verdict).toBe("costs");
    expect(f.holds).toBe(-10);
  });

  it("gives a 90% range from the spread between people", () => {
    // changes 4,6,8,10,12 against 0,1,2,3,4: difference 6, standard error sqrt(2.5), 5 degrees of freedom, t 2.015
    const rows = [...five((i) => person(`u${i}`, 30, 26 - 2 * i, ON)), ...five((i) => person(`n${i}`, 30, 30 - i, OFF))];
    const [f] = analyse([claim()], rows, STANDARD);
    expect(f.perItem).toBeCloseTo(6);
    expect(f.perItemLow).toBeCloseTo(6 - 2.015 * Math.sqrt(2.5), 3);
    expect(f.perItemHigh).toBeCloseTo(6 + 2.015 * Math.sqrt(2.5), 3);
    expect(tQuantile95(5)).toBeCloseTo(2.015, 3);
  });

  it("counts nothing when the range includes zero", () => {
    // changes -6,-3,1,5,9 (mean 1.2) against 0,1,2,3,4 (mean 2)
    const now = [36, 33, 29, 25, 21];
    const rows = [...five((i) => person(`u${i}`, 30, now[i], ON)), ...five((i) => person(`n${i}`, 30, 30 - i, OFF))];
    const [f] = analyse([claim()], rows, STANDARD);
    expect(f.verdict).toBe("unproven");
    expect(f.holds).toBe(0);
    expect(f.bridge.reduce((a, s) => a + s.hours, 0) - f.bridge[f.bridge.length - 1].hours).toBe(0);
  });

  it("does not judge with fewer than five people on either side", () => {
    const rows = [...five((i) => person(`u${i}`, 20, 12, ON)), ...five((i) => person(`n${i}`, 20, 18, OFF))]
      .filter((r) => r.person !== "n4");
    const [f] = analyse([claim()], rows, STANDARD);
    expect(f.verdict).toBe("unjudged");
    expect(f.holds).toBe(0);
    expect(f.others).toBeNull();
    expect(f.reason).toContain("4");
  });

  it("counts one saving once when two efforts claim the same work", () => {
    const rows = [...five((i) => person(`u${i}`, 20, 12, ON)), ...five((i) => person(`n${i}`, 20, 18, OFF))];
    const found = analyse([claim({ hours: 40 }), claim({ claim: "Basics class", hours: 25 })], rows, STANDARD);
    expect(found).toHaveLength(1);
    expect(found[0].claimed).toBe(65);
    expect(found[0].bridge[1].hours).toBe(-25);
    expect(found[0].holds).toBe(20);
  });
});

describe("who is a regular user", () => {
  const base = [...five((i) => person(`u${i}`, 20, 12, ON)), ...five((i) => person(`n${i}`, 20, 18, OFF))];

  it("moves people out when the bar goes up", () => {
    const rows = [...base, ...person("light", 20, 16, [3, 3, 3, 3])];
    expect(analyse([claim()], rows, STANDARD)[0].regular).toBe(6);
    const strict = analyse([claim()], rows, { share: 50, weeks: 3 })[0];
    // Some use, below the bar: not a regular user, and not a clean comparison either.
    expect([strict.regular, strict.lapsed, strict.notStarted]).toEqual([5, 1, 5]);
  });

  it("keeps people who tried it and stopped out of both groups", () => {
    const rows = [...base, ...person("gone", 20, 19, [8, 8, 0, 0])];
    const [f] = analyse([claim()], rows, STANDARD);
    expect([f.regular, f.lapsed, f.notStarted]).toEqual([5, 1, 5]);
    expect(f.holds).toBe(20);
  });

  it("does not hold a week off against anybody", () => {
    const rows = [...base, ...person("leave", 20, 12, ON).map((r) => (r.week === 4 || r.week === 5
      ? { ...r, items: 0, minutes: 0, ai: 0 } : r))];
    expect(analyse([claim()], rows, STANDARD)[0].regular).toBe(6);
  });

  it("leaves out new people and people who used AI before the start", () => {
    const rows = [...base,
      ...person("new", 20, 5, ON).filter((r) => r.week >= 3),
      ...person("early", 20, 5, ON).map((r) => (r.week < 3 ? { ...r, ai: 9 } : r))];
    const [f] = analyse([claim()], rows, STANDARD);
    expect(f.leftOut).toBe(2);
    expect(f.holds).toBe(20);
  });
});

describe("dates and totals", () => {
  const rows = [...five((i) => person(`u${i}`, 20, 12, ON)), ...five((i) => person(`n${i}`, 20, 18, OFF))];

  it("waits until there are four weeks after the start", () => {
    const [f] = analyse([claim({ start: 4 })], rows, STANDARD);
    expect(f.verdict).toBe("unjudged");
    expect(f.reason).toContain("four full weeks");
  });

  it("says so when no week was logged before the start", () => {
    const [f] = analyse([claim({ start: 1 })], rows, STANDARD);
    expect(f.verdict).toBe("unjudged");
    expect(f.reason).toContain("before");
  });

  it("adds up from the rows on the screen", () => {
    const second = [...five((i) => person(`u${i}`, 20, 12, ON, 5, "B")), ...five((i) => person(`n${i}`, 20, 18, OFF, 0, "B"))];
    const found = analyse([claim(), claim({ task: "B", hours: 10 })], [...rows, ...second], STANDARD);
    const t = totals(found);
    expect([t.claimed, t.holds]).toEqual([50, 10]);
    expect(t.bridge[t.bridge.length - 1].hours).toBe(10);
    expect(t.bridge.slice(0, -1).reduce((a, s) => a + s.hours, 0)).toBe(10);
  });
});

it("shows no step for work claimed twice when there is one claim", () => {
  const one = analyse([{ task: "A", team: "T", claim: "C", hours: 35, start: 3, connector: "none" }], [], { share: 25, weeks: 3 });
  expect(one[0].bridge.map((b) => b.hours)).toEqual([35, -35, 0]);
});
