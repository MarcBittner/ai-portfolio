import { describe, expect, it } from "vitest";
import { offset, type Alert, type Desk, type Log, type Severity } from "./model";
import { headcount, replay } from "./replay";
import { evidence, missBound, needed } from "./evidence";
import { advise, applyFix } from "./advise";

const H = 60;
const alert = (at: number, minutes: number, severity: Severity = "low", over: Partial<Alert> = {}): Alert =>
  ({ at, minutes, severity, rule: "R", real: false, agent: "", ...over });
// Monday 2 November 2026 is the first day after the United States leaves summer time.
const log = (alerts: Alert[], days = 2): Log => ({ start: "2026-11-02", days, alerts });
const desk = (over: Partial<Desk> = {}): Desk => ({
  sites: [{ name: "Base", zone: "UTC", hireCost: 100 }],
  shifts: [{ id: "s", name: "Day", site: "Base", start: 0, length: 24 * H, weekday: 1, weekend: 1 }],
  work: [], clocks: "2026-11-02", limits: { critical: 15, high: 60, medium: 240, low: 1440 }, target: { critical: 1, high: 1, medium: 0, low: 0 },
  missLimit: 0.01, sample: 10, agentPrice: 0, agentRules: [], ...over,
});
const waits = (d: Desk, l: Log) => replay(d, l).waits;

describe("the queue", () => {
  it("makes an alert wait while the only analyst is busy", () => {
    expect(waits(desk(), log([alert(0, 10), alert(5, 10)]))).toEqual([0, 5]);
  });
  it("takes a critical alert before older low ones, but does not drop work in hand", () => {
    // The low one from minute 1 waits for the first (until 10) and the critical one (until 30).
    expect(waits(desk(), log([alert(0, 10), alert(1, 10), alert(2, 20, "critical")]))).toEqual([0, 29, 8]);
  });
  it("leaves alerts for the next shift when nobody is in", () => {
    const d = desk({ shifts: [{ id: "s", name: "Day", site: "Base", start: 0, length: 8 * H, weekday: 1, weekend: 1 }] });
    expect(waits(d, log([alert(8 * H + 10, 5)]))).toEqual([16 * H - 10]);
  });
  it("lets a person finish the alert in hand after the shift ends", () => {
    const d = desk({ shifts: [{ id: "s", name: "Day", site: "Base", start: 0, length: 8 * H, weekday: 1, weekend: 1 }] });
    expect(waits(d, log([alert(8 * H - 5, 30), alert(8 * H - 4, 5)]))).toEqual([0, 16 * H + 4]);
  });
  it("counts an alert that waits exactly the limit as in time", () => {
    const r = replay(desk(), log([alert(0, 15), alert(0, 5, "critical"), alert(0, 16, "critical")]));
    expect(r.waits).toEqual([21, 0, 5]);
    expect(replay(desk(), log([alert(0, 15), alert(0, 15, "critical"), alert(0, 1, "critical")])).late.critical).toBe(0);
    expect(replay(desk(), log([alert(0, 15), alert(0, 16, "critical"), alert(0, 1, "critical")])).late.critical).toBe(1);
  });
  it("closes nothing itself unless the rule is handed to the agent", () => {
    const many = Array.from({ length: 20 }, (_, i) => alert(i * 30, 10, "medium", { agent: "harmless", real: i === 5 }));
    expect(replay(desk(), log(many)).closed).toBe(0);
    const r = replay(desk({ agentRules: ["R"] }), log(many));
    // Every tenth closure goes to a person; alert 5 was real and is closed by the agent.
    expect([r.closed, r.missed, r.byPeople]).toEqual([18, 1, 2]);
  });
  it("keeps critical alerts and escalations with people", () => {
    const r = replay(desk({ agentRules: ["R"] }), log([alert(0, 1, "critical", { agent: "harmless" }), alert(5, 1, "low", { agent: "escalate" })]));
    expect(r.closed).toBe(0);
  });
});

describe("who is on the queue", () => {
  const sites = [{ name: "India", zone: "Asia/Kolkata", hireCost: 1 }, { name: "US", zone: "America/Chicago", hireCost: 1 }, { name: "Mexico", zone: "America/Mexico_City", hireCost: 1 }];
  const shift = (site: string, start: number) => [{ id: "s", name: "x", site, start, length: 9 * H, weekday: 3, weekend: 1 }];
  it("knows the clocks of each site, and that only the US one moves", () => {
    expect(["Asia/Kolkata", "America/Chicago", "America/Mexico_City"].map((z) => [offset(z, "2026-11-02"), offset(z, "2026-07-01")])).toEqual([[330, 330], [-360, -300], [-360, -360]]);
  });
  it("puts a shift at its local time", () => {
    const people = headcount(desk({ sites, shifts: shift("India", 10 * H) }), log([]));
    // 10:00 in India is 04:30 UTC and 19:00 is 13:30 UTC.
    expect([4 * H + 29, 4 * H + 30, 13 * H + 29, 13 * H + 30].map((m) => people[m])).toEqual([0, 3, 3, 0]);
  });
  it("moves the US shift one hour in summer", () => {
    const at = (clocks: string) => headcount(desk({ sites, shifts: shift("US", 13 * H + 30), clocks }), log([])).indexOf(3);
    expect([at("2026-11-02"), at("2026-07-01")]).toEqual([19 * H + 30, 18 * H + 30]);
  });
  it("uses the weekend numbers on the local Saturday", () => {
    const people = headcount(desk({ sites, shifts: shift("India", 1 * H) }), log([], 7));
    // Saturday 01:00 in India is Friday 19:30 UTC.
    expect(people[4 * 1440 + 19 * H + 30]).toBe(1);
  });
  it("takes people off the queue for other work, never below zero", () => {
    const work = [{ id: "w", name: "Review", site: "Base", start: 2 * H, length: H, people: 5, weekend: false }];
    const people = headcount(desk({ work }), log([]));
    expect([people[2 * H - 1], people[2 * H], people[3 * H]]).toEqual([1, 0, 1]);
  });
});

it("agrees with a second replay that tracks each analyst by name", () => {
  let seed = 3;
  const rnd = (n: number) => (seed = (seed * 1103515245 + 12345) % 2147483648) % n;
  const rank = { critical: 0, high: 1, medium: 2, low: 3 };
  for (let k = 0; k < 40; k++) {
    const n = 1 + rnd(3);
    const alerts = Array.from({ length: 120 }, () => alert(rnd(2000), 1 + rnd(40), (["critical", "high", "medium", "low"] as const)[rnd(4)])).sort((a, b) => a.at - b.at);
    const free = Array(n).fill(0);
    const left = alerts.map((a, i) => ({ ...a, i }));
    const slow: number[] = [];
    while (left.length) {
      const who = free.indexOf(Math.min(...free));
      const now = Math.max(free[who], Math.min(...left.map((a) => a.at)));
      const next = left.filter((a) => a.at <= now).sort((a, b) => rank[a.severity] - rank[b.severity] || a.i - b.i)[0];
      left.splice(left.indexOf(next), 1);
      slow[next.i] = now - next.at;
      free[who] = now + next.minutes;
    }
    const d = desk({ shifts: [{ id: "s", name: "Day", site: "Base", start: 0, length: 1440, weekday: n, weekend: n }] });
    expect(waits(d, log(alerts))).toEqual(slow);
  }
});

describe("what the agent may close", () => {
  it("needs 299 clean cases for a limit of 1%", () => {
    expect(missBound(0, 299)).toBeLessThanOrEqual(0.01);
    expect(missBound(0, 298)).toBeGreaterThan(0.01);
    expect(needed(0, 0.01)).toBe(299);
  });
  it("needs 473 cases after one miss", () => expect(needed(1, 0.01)).toBe(473));
  it("matches a bound computed by hand", () => {
    // No miss in 10: 1 - 0.05^(1/10) = 0.2589. All missed: 1.
    expect(missBound(0, 10)).toBeCloseTo(0.2589, 4);
    expect(missBound(3, 3)).toBe(1);
    expect(missBound(0, 0)).toBe(1);
  });
  it("counts only alerts the agent called harmless", () => {
    const l = log([alert(0, 1, "low", { agent: "harmless" }), alert(1, 1, "low", { agent: "harmless", real: true }), alert(2, 1, "low", { agent: "escalate", real: true }), alert(3, 1, "critical", { agent: "harmless" })]);
    expect(evidence(l, 0.01)[0]).toMatchObject({ rule: "R", cases: 2, misses: 1, allowed: false });
  });
});

describe("the advice", () => {
  const review = [{ id: "w", name: "Review", site: "Base", start: 2 * H, length: 2 * H, people: 1, weekend: true }];
  const two = desk({ work: review });
  it("moves the meeting when that alone is enough", () => {
    const a = advise(two, log([alert(2 * H, 10, "critical"), alert(26 * H, 10, "critical")]));
    expect(a.plan!.fixes).toHaveLength(1);
    expect(a.plan!.fixes[0].kind).toBe("work");
    expect(a.plan!).toMatchObject({ meets: true, cost: 0 });
  });
  it("hires when no free change can work", () => {
    // Two critical alerts at the same minute, each taking 40 minutes, need two people.
    const a = advise(desk(), log([alert(5 * H, 40, "critical"), alert(5 * H, 40, "critical")]));
    expect(a.plan!.fixes.map((f) => f.kind)).toEqual(["hire"]);
    expect(a.plan!.cost).toBe(100);
  });
  it("offers nothing when the target is met", () => expect(advise(desk(), log([alert(0, 5, "critical")])).plan).toBeNull());
  it("never offers the agent for a rule without the evidence", () => {
    const many = Array.from({ length: 298 }, (_, i) => alert(i * 9, 10, "high", { agent: "harmless" }));
    const has = (alerts: Alert[]) => advise(desk(), log(alerts, 3)).singles.some((f) => f.fix.kind === "agent");
    expect(has(many)).toBe(false);
    expect(has([...many, alert(2700, 10, "high", { agent: "harmless" })])).toBe(true);
  });
  it("applying the plan gives the numbers it promised", () => {
    const l = log([alert(2 * H, 10, "critical"), alert(26 * H, 10, "critical")]);
    const a = advise(two, l);
    expect(replay(a.plan!.fixes.reduce(applyFix, two), l).late).toEqual(a.plan!.late);
  });
});
