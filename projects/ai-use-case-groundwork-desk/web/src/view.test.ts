import { describe, expect, it } from "vitest";
import type { Plan, Row, Workbook } from "./types";
import { changes, lanes, looser, money } from "./view";

const row = (id: string, finish: number | null): Row => ({ id, finish, why: "X takes its place." }) as Row;
const plan = (value: number, rows: Row[], extra: Partial<Plan> = {}): Plan =>
  ({ value, requests: rows, levers: [], in_progress: [], schedule: [], ...extra }) as unknown as Plan;
const wb = {
  requests: [{ id: "A", name: "Triage" }, { id: "B", name: "Letters" }, { id: "C", name: "Alerts" }],
  team: [{ role: "DE", people: 2 }, { role: "ML", people: 0 }],
} as unknown as Workbook;

describe("what changed", () => {
  it("names what came in, what fell out, what moved and the money", () => {
    const text = changes(wb, plan(100, [row("A", null), row("B", 8), row("C", 5)]), plan(140, [row("A", 19), row("B", null), row("C", 6)]));
    expect(text).toEqual(["Triage can now be promised for week 19.", "Letters drops out. X takes its place.",
      "Alerts moves 1 week later, to week 6.", "Value by year end goes up by $40."]);
  });
  it("says nothing when nothing moved", () => {
    const p = plan(1, [row("A", 3)]);
    expect(changes(wb, p, p)).toEqual([]);
  });
  it("reports when a hire starts to pay for itself", () => {
    const lever = (net: number) => ({ levers: [{ key: "role:ML", name: "One more ML", net }] }) as unknown as Partial<Plan>;
    expect(changes(wb, plan(1, [], lever(-5)), plan(1, [], lever(5)))).toEqual(["One more ML would now pay for itself this year."]);
  });
});

it("gives each person a lane and leaves out empty roles", () => {
  const s = [{ key: "g", role: "DE", person: 2, kind: "groundwork", start: 0, end: 3 }, { key: "w", role: null, person: 0, kind: "wait", start: 0, end: 4 }];
  expect(lanes(plan(0, [], { schedule: s } as unknown as Partial<Plan>), wb).map((l) => [l.label, l.slots.length]))
    .toEqual([["DE 1", 0], ["DE 2", 1], ["Signature", 1]]);
});

it("treats silence as stricter than an approval step", () => {
  expect(looser("approval", "not_mentioned")).toBe(true);
  expect(looser("prohibited", "approval")).toBe(false);
  expect(money(-1234.4)).toBe("-$1,234");
});
