import { describe, expect, it } from "vitest";
import { DEFAULT_RULES, type Plan, type Start } from "./model";
import { planTeam, preference, whyNot } from "./planner";
import { runTeam, slip, type TeamRun } from "./team";
import { PLACES } from "./time";

const RULES = { ...DEFAULT_RULES, buddyWeeks: 8, rampWeeks: 16, interviewLoad: 1 };

/** Small fixed-seed generator, so that a failure can be repeated. */
function dice(seed: number) {
  let x = seed;
  const next = () => ((x = (x * 1103515245 + 12345) % 2147483648) / 2147483648);
  return { below: (n: number) => Math.floor(next() * n), pick: <T>(from: T[]) => from[Math.floor(next() * from.length)] };
}

function randomPlan(seed: number, openStarts: number): Plan {
  const d = dice(seed);
  const places = Object.keys(PLACES);
  const level = () => d.pick(["senior", "mid", "junior"] as const);
  return {
    monday: "2027-01-04",
    targetWeek: 52,
    teams: [{ name: "T", upkeep: d.below(2) }],
    people: [
      { id: "M", team: "T", role: "manager", level: "senior", place: "Denver", cleared: true, leaves: null },
      ...Array.from({ length: 3 + d.below(5) }, (_, i) => ({
        id: `P${i}`, team: "T", role: "engineer" as const, level: i ? level() : ("senior" as const), place: d.pick(places), cleared: d.below(3) > 0, leaves: d.below(8) ? null : 20 + d.below(30),
      })),
    ],
    starts: Array.from({ length: openStarts + 2 }, (_, i) => ({
      id: `R${i}`, team: "T", role: i === 2 ? "manager" : "engineer", level: level(), place: d.pick(places), cleared: d.below(2) > 0, week: i < 2 ? d.below(10) : 8 + d.below(45), signed: i < 2,
    })),
    commitments: [0, 1].map((i) => ({ id: `C${i}`, name: `Work ${i}`, team: "T", due: 10 + d.below(35), effort: 20 + d.below(80), cleared: d.below(2) > 0, held: d.below(3) > 0 })),
    rules: RULES,
  };
}

describe("planner, on 40 random teams", () => {
  for (const holdDates of [true, false])
    it(`${holdDates ? "holding" : "releasing"} the dates: every move has a reason and nothing gets worse than the signed starts alone`, () => {
      for (let seed = 1; seed <= 20; seed++) {
        const plan = randomPlan(seed, 7);
        const found = planTeam(plan, "T", holdDates);
        const signed = plan.starts.filter((s) => s.signed);
        const alone = runTeam(plan, "T", signed);
        expect(found.run.noBuddy.length, `seed ${seed}`).toBeLessThanOrEqual(alone.noBuddy.length);
        expect(found.run.overWeeks, `seed ${seed}`).toBeLessThanOrEqual(alone.overWeeks);
        expect(found.starts.length + found.dropped.length).toBe(plan.starts.length);
        for (const s of signed) expect(found.starts.find((x) => x.id === s.id)!.week).toBe(s.week);
        for (const wish of plan.starts.filter((s) => !s.signed)) {
          const at = found.starts.find((s) => s.id === wish.id)?.week;
          if (at === wish.week) continue;
          const nearer = preference(plan, wish.week);
          for (const week of [wish.week, ...(at === undefined ? nearer : nearer.slice(0, nearer.indexOf(at)))])
            expect(whyNot(plan, "T", found.starts, wish.id, week, holdDates), `seed ${seed} ${wish.id} week ${week}`).not.toEqual([]);
        }
      }
    });
});

/** Tries each combination of start weeks for the open starts and returns the most people that fit by the target. */
function exhaustive(plan: Plan): number {
  const signed = plan.starts.filter((s) => s.signed);
  const open = plan.starts.filter((s) => !s.signed);
  const alone = runTeam(plan, "T", signed);
  const fits = (r: TeamRun) =>
    r.noBuddy.length <= alone.noBuddy.length && r.overWeeks <= alone.overWeeks &&
    r.forecasts.every((f, i) => !plan.commitments.find((c) => c.id === f.id)!.held || slip(f) <= slip(alone.forecasts[i]));
  let most = -1;
  const walk = (i: number, starts: Start[], count: number) => {
    if (count + open.length - i <= most) return;
    if (i === open.length) {
      if (fits(runTeam(plan, "T", starts))) most = count;
      return;
    }
    for (let week = 12; week <= 52; week += 1) walk(i + 1, [...starts, { ...open[i], week }], count + 1);
    walk(i + 1, starts, count);
  };
  walk(0, signed, signed.length);
  return most;
}

it("gets as many people in by the target as trying every combination, on 12 small teams", () => {
  const gaps = [];
  for (let seed = 100; seed < 112; seed++) {
    const plan = { ...randomPlan(seed, 2) };
    const got = planTeam(plan, "T", true).starts.filter((s) => s.week <= 52).length;
    gaps.push(exhaustive(plan) - got);
  }
  expect(gaps).toEqual(gaps.map(() => 0));
}, 60_000);
