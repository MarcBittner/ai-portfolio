import { describe, expect, it } from "vitest";
import { DAY, binomialTail, chanceP, decide, expandLine, half, judge, rollbackLine } from "./engine";
import type { Plan, Session } from "./engine";

const T0 = Date.UTC(2026, 0, 5);
const PLAN: Plan = { share: 0.5, minGain: 0.03, window: 7, lastDay: T0 + 90 * DAY };
type Kind = "good" | "later" | "same" | "no" | "tech";
/** `later` said fixed but called on day 3; `same` said fixed but called after 6 hours. */
function homes(arm: "new" | "old", kinds: Partial<Record<Kind, number>>, o: { provider?: string; app?: string; day?: number; tag?: string } = {}): Session[] {
  const out: Session[] = [];
  for (const [k, n] of Object.entries(kinds) as [Kind, number][]) for (let i = 0; i < n; i++) {
    const started = T0 + (o.day ?? 0) * DAY;
    out.push({ home: `${o.tag ?? ""}${o.provider ?? "P"}${o.app ?? "1"}-${arm}-${k}-${i}-${o.day ?? 0}`, provider: o.provider ?? "P", app: o.app ?? "1", arm, started,
      saidFixed: k !== "no" && k !== "tech", called: k === "later" ? started + 3 * DAY : k === "same" ? started + DAY / 4 : null, technician: k === "tech" ? started + 2 * DAY : null });
  }
  return out;
}
const END = T0 + 30 * DAY;

describe("what counts as fixed the first time", () => {
  it("needs the home to say fixed and to stay away for the whole window", () => {
    const log = [...homes("new", { good: 2, later: 3, same: 1, no: 4, tech: 1 }), ...homes("old", { good: 5, no: 6 })];
    const j = judge(log, PLAN, END);
    expect(j.arms.new).toMatchObject({ homes: 11, counted: 11, said: 6, back: 5, tech: 1, fixed: 2 });
    expect(j.arms.old).toMatchObject({ counted: 11, said: 5, fixed: 5 });
  });
  it("counts a second session from the same home as a home that came back", () => {
    const [a] = homes("new", { good: 1 });
    const j = judge([a, { ...a, started: a.started + 5 * DAY }, ...homes("old", { good: 1 })], PLAN, END);
    expect(j.arms.new).toMatchObject({ homes: 1, counted: 1, fixed: 0, back: 1 });
  });
  it("forgives a second session after the window", () => {
    const [a] = homes("new", { good: 1 });
    expect(judge([a, { ...a, started: a.started + 8 * DAY }, ...homes("old", { good: 1 })], PLAN, END).arms.new.fixed).toBe(1);
  });
  it("leaves out homes younger than the window, also those that already called", () => {
    const j = judge([...homes("new", { good: 3 }), ...homes("new", { same: 2, good: 2 }, { day: 27 }), ...homes("old", { good: 1 })], PLAN, END);
    expect(j.arms.new).toMatchObject({ homes: 7, counted: 3, fixed: 3 });
  });
  it("drops homes that saw both versions and says how many", () => {
    const [a] = homes("new", { good: 1 });
    const j = judge([a, { ...a, arm: "old", started: a.started + DAY }, ...homes("new", { good: 2 }, { tag: "x" }), ...homes("old", { good: 2 }, { tag: "x" })], PLAN, END);
    expect(j.both).toBe(1);
    expect(j.arms.new.homes + j.arms.old.homes).toBe(4);
  });
});

describe("the numbers, against values worked out by hand", () => {
  it("range for weekly looks", () => {
    // V=.0004, tau=.03: sqrt(2*.0004*.0013/.0009 * ln(sqrt(3.25)/.05)) = .06437
    expect(half(0.0004, 0.03, 0.05)).toBeCloseTo(0.06437, 4);
  });
  it("split check", () => {
    // 600 against 500: chi square 9.0909, p = .00257
    expect(chanceP(600, 500, 0.5)).toBeCloseTo(0.00257, 4);
    expect(chanceP(100, 900, 0.1)).toBeCloseTo(1, 6);
  });
  it("binomial tail and the line where a rollout goes back", () => {
    expect(binomialTail(10, 0.1, 4)).toBeCloseTo(0.0128, 4);
    expect(rollbackLine(10, 0.1)).toBe(5); // P(5 or more) = .0016, P(4 or more) = .0128
    expect(expandLine(10, 5)).toBeCloseTo(0.6458, 2); // the rate that reaches 5 of 10 nine times in ten
  });
  it("large samples do not underflow", () => {
    expect(rollbackLine(20000, 0.1)).toBeGreaterThan(2060);
    expect(rollbackLine(20000, 0.1)).toBeLessThan(2130);
  });
  it("averages inside providers, so a lopsided mix cannot fake a gain", () => {
    // Inside each provider the versions tie: 80% at A, 20% at B. Pooled, the new one looks 30 points better.
    const log = [...homes("new", { good: 300 * 0.8, no: 300 * 0.2 }, { provider: "A" }), ...homes("old", { good: 80, no: 20 }, { provider: "A" }),
      ...homes("new", { good: 20, no: 80 }, { provider: "B" }), ...homes("old", { good: 60, no: 240 }, { provider: "B" })];
    expect(judge(log, PLAN, END).gain).toBeCloseTo(0, 10);
  });
  it("keeps false results under 5% when somebody looks every week, where the usual test does not", () => {
    let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    let ours = 0, usual = 0; const runs = 600;
    for (let r = 0; r < runs; r++) {
      let a = 0, b = 0, n = 0, hitO = false, hitU = false;
      for (let w = 0; w < 12; w++) {
        for (let i = 0; i < 200; i++) { a += rnd() < 0.5 ? 1 : 0; b += rnd() < 0.5 ? 1 : 0; n++; }
        const pa = a / n, pb = b / n, V = (pa * (1 - pa) + pb * (1 - pb)) / n, d = Math.abs(pa - pb);
        hitO ||= d > half(V, 0.03, 0.05); hitU ||= d > 1.96 * Math.sqrt(V);
      }
      ours += hitO ? 1 : 0; usual += hitU ? 1 : 0;
    }
    expect(ours / runs).toBeLessThan(0.05);
    expect(usual / runs).toBeGreaterThan(0.12);
  });
});

describe("the call", () => {
  const big = (n: number, f: number, l = 0): Partial<Record<Kind, number>> => ({ good: Math.round(n * f), later: Math.round(n * l), no: n - Math.round(n * f) - Math.round(n * l) });
  it("ships a gain that holds", () => {
    const d = decide([...homes("new", big(3000, 0.6)), ...homes("old", big(3000, 0.5))], PLAN, END);
    expect(d.call).toBe("ship");
  });
  it("stops one that only delays the call, and ships the same log when nobody waits for the call", () => {
    const log = [...homes("new", big(6500, 0.5, 0.15)), ...homes("old", big(6500, 0.5, 0.02))];
    const d = decide(log, PLAN, END);
    expect(d.dashboard.says).toBe("ship");
    expect(d.call).toBe("stop");
    expect(d.reason).toBe("delayed");
    expect(decide(log, { ...PLAN, window: 1 }, END).call).toBe("ship");
  });
  it("stops a harmful one", () => {
    expect(decide([...homes("new", big(3000, 0.4)), ...homes("old", big(3000, 0.5))], PLAN, END)).toMatchObject({ call: "stop", reason: "harm" });
  });
  it("stops one that sends more technicians even when it fixes more", () => {
    const log = [...homes("new", { good: 1900, tech: 400, no: 700 }), ...homes("old", { good: 1500, tech: 90, no: 1410 })];
    expect(decide(log, PLAN, END)).toMatchObject({ call: "stop", reason: "technicians" });
  });
  it("ships but not at the provider where it hurts", () => {
    const log = [...homes("new", big(4000, 0.62), { provider: "A" }), ...homes("old", big(4000, 0.5), { provider: "A" }),
      ...homes("new", big(1200, 0.35), { provider: "B" }), ...homes("old", big(1200, 0.5), { provider: "B" })];
    expect(decide(log, PLAN, END)).toMatchObject({ call: "part", keepOut: ["B"] });
  });
  it("does not ship a sure gain that is smaller than the one you need", () => {
    const log = [...homes("new", big(40000, 0.515)), ...homes("old", big(40000, 0.5))];
    const d = decide(log, PLAN, END);
    expect(d.judged.range.low).toBeGreaterThan(0);
    expect(d.judged.range.high).toBeLessThan(0.03);
    expect(d).toMatchObject({ call: "stop", reason: "small" });
  });
  it("keeps the providers where it wins when one large provider pulls the sum below zero", () => {
    const log = [...homes("new", big(3000, 0.62), { provider: "A" }), ...homes("old", big(3000, 0.5), { provider: "A" }),
      ...homes("new", big(6000, 0.35), { provider: "B" }), ...homes("old", big(6000, 0.5), { provider: "B" })];
    const d = decide(log, PLAN, END);
    expect(d.judged.range.high).toBeLessThan(0);
    expect(d).toMatchObject({ call: "part", keepOut: ["B"] });
    expect(d.rest!.gain).toBeCloseTo(0.12, 6);
  });
  it("names a provider that is hurt while the test goes on", () => {
    const log = [...homes("new", big(700, 0.56), { provider: "A" }), ...homes("old", big(700, 0.5), { provider: "A" }),
      ...homes("new", big(300, 0.25), { provider: "B" }), ...homes("old", big(300, 0.5), { provider: "B" }),
      ...homes("new", { good: 50 }, { provider: "A", day: 29 }), ...homes("old", { good: 50 }, { provider: "A", day: 29 })];
    expect(decide(log, { ...PLAN, lastDay: T0 + 9000 * DAY }, END)).toMatchObject({ call: "wait", keepOut: ["B"] });
  });
  it("blames later calls only when more of the tapped homes came back", () => {
    const log = [...homes("new", big(40000, 0.515, 0.02)), ...homes("old", big(40000, 0.5, 0.02))];
    expect(decide(log, PLAN, END).reason).toBe("small");
  });
  it("does not trust a split that is off, names the app version, and recovers without it", () => {
    const log = [...homes("new", big(2500, 0.6), { app: "6.1" }), ...homes("old", big(2500, 0.5), { app: "6.1" }),
      ...homes("new", { good: 300, no: 100 }, { app: "6.2" }), ...homes("old", { good: 400, no: 400 }, { app: "6.2" })];
    const d = decide(log, PLAN, END);
    expect(d).toMatchObject({ call: "repair", culprit: { field: "app", value: "6.2" } });
    expect(d.dashboard.says).toBe("ship");
    expect(decide(log, { ...PLAN, leaveOut: [{ field: "app", value: "6.2" }] }, END).call).toBe("ship");
  });
  it("does not trust a log where many homes saw both versions", () => {
    const base = [...homes("new", big(500, 0.6)), ...homes("old", big(500, 0.5))];
    const twice = homes("new", { good: 30 }, { tag: "x" }).flatMap((s) => [s, { ...s, arm: "old" as const, started: s.started + 3600e3 }]);
    expect(decide([...base, ...twice], PLAN, END)).toMatchObject({ call: "repair", reason: "both" });
  });
  it("waits with a date, and gives up when the date is past the last day", () => {
    const log = [...Array(28).keys()].flatMap((day) => [...homes("new", { good: 11, no: 9 }, { day }), ...homes("old", { good: 10, no: 10 }, { day })]);
    const far = decide(log, { ...PLAN, lastDay: T0 + 5000 * DAY }, T0 + 28 * DAY);
    expect(far.call).toBe("wait");
    expect(far.readyOn!).toBeGreaterThan(T0 + 28 * DAY);
    expect(decide(log, { ...PLAN, lastDay: far.readyOn! - 2 * DAY }, T0 + 28 * DAY)).toMatchObject({ call: "stop", reason: "tooslow" });
  });
  it("answers an empty side with a wait, not with a number", () => {
    expect(decide(homes("new", { good: 5 }), PLAN, END).call).toBe("repair");
    expect(decide([...homes("new", { good: 3 }, { day: 29 }), ...homes("old", { good: 3 }, { day: 29 })], PLAN, END)).toMatchObject({ call: "wait", reason: "young" });
  });
});
