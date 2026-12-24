import { describe, expect, it } from "vitest";
import { analyse, totals } from "./rules";
import { makePlan, waitingGain } from "./plan";
import { DEFAULTS, factsFor, findingsOf, load, save, start } from "./store";

const box = () => {
  const m = new Map<string, string>();
  return { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => void m.set(k, v), removeItem: (k: string) => void m.delete(k) };
};

describe("the sample", () => {
  const f = findingsOf(start());
  it("tells the story the page tells", () => {
    const t = totals(f);
    expect([t.claimed, t.holds, t.low, t.high]).toEqual([850, 179, 120, 238]);
    expect(Object.fromEntries(f.map((x) => [x.task, x.verdict]))).toEqual({
      "Broker email replies": "unproven", "Claim file summaries": "proven", "Meeting notes to actions": "proven",
      "Renewal quote comparison": "proven", "Policy change letters": "costs", "Month-end commentary": "proven",
      "Contract clause search": "unjudged",
    });
  });
  it("changes the plan when the connector review is done", () => {
    expect(makePlan(f, DEFAULTS.plan).gain).toBe(67);
    expect(waitingGain(f, DEFAULTS.plan, "Renewal quote comparison")).toBe(66);
  });
  it("changes the verdict when the bar for a regular user goes up", () => {
    const s = start();
    const strict = analyse(s.claims, s.rows, { share: 50, weeks: 3 });
    expect(strict.find((x) => x.task === "Meeting notes to actions")!.verdict).toBe("unjudged");
    expect(totals(strict).holds).toBeLessThan(179);
  });
});

describe("a reload", () => {
  it("brings back settings and the reader's own tables", () => {
    const b = box();
    const own = { claims: "task,team,claim,hours,start_week,connector\nA,T,C,10,3,none", log: "task,person,week,items,minutes,returned,ai_items\nA,p,1,5,50,0,0" };
    save(b, { ...start(), own, approved: ["A"], plan: { ...DEFAULTS.plan, hours: 9 } });
    const s = load(b);
    expect(s.claims[0].task).toBe("A");
    expect(s.rows).toHaveLength(1);
    expect([s.plan.hours, s.approved]).toEqual([9, ["A"]]);
  });
  it("starts from the sample when the stored state is broken", () => {
    for (const bad of ["{", "null", "[]", '{"plan":{"hours":"x"}}', '{"plan":{"hours":1e9},"standard":5,"own":{"log":3}}']) {
      const b = box();
      b.setItem("proven-hours", bad);
      expect(totals(findingsOf(load(b))).claimed).toBe(850);
      expect(load(b).plan.hours).toBe(DEFAULTS.plan.hours);
    }
  });
  it("goes on when the browser refuses to store", () => {
    expect(save({ setItem: () => { throw new Error("full"); } }, start())).toBe(false);
  });
});

it("sends totals and names, never a line of the log", () => {
  const s = start();
  const f = findingsOf(s);
  const facts = factsFor(f, makePlan(f, s.plan), s.money);
  expect(Object.keys(facts).sort()).toEqual(["claimed", "high", "holds", "low", "plan", "plan_gain", "plan_hours", "rate", "seat_price", "seats", "tasks", "waiting"]);
  expect(JSON.stringify(facts)).not.toMatch(/"[A-Z]\d\d"/);
  expect(facts.waiting).toEqual([{ task: "Renewal quote comparison" }]);
});
