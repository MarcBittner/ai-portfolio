import { expect, test } from "vitest";
import type { Desk, Plan } from "./types";
import { amount, endIncident, keepOut, letDecide, list, putIn, short, startIncident, steps, usd } from "./view";

const desk = (security = 42): Desk => ({
  agenda: { asks: [], processes: [], capacity: { security, data: 1, ai: 1, legal: 1, funds: 1 },
    policy: { no_baseline: 50, estimate: 25, freed_time: 0 }, force: [], out: [] },
  recorded: null, incident: 0,
});

test("the incident takes its days once, however often it is pressed, and gives the same back", () => {
  const hit = startIncident(startIncident(desk()));
  expect(hit.agenda.capacity.security).toBe(30);
  expect(endIncident(hit).agenda.capacity.security).toBe(42);
  expect(startIncident(desk(5)).agenda.capacity.security).toBe(0);
  expect(endIncident(startIncident(desk(5))).agenda.capacity.security).toBe(5);
});

test("an ask is never both put in and kept out", () => {
  const d = keepOut(putIn(desk(), ["A", "B"]), "A");
  expect([d.agenda.force, d.agenda.out]).toEqual([["B"], ["A"]]);
  expect(letDecide(d, "A").agenda.out).toEqual([]);
  expect(putIn(d, ["A"]).agenda.out).toEqual([]);
});

test("each bar starts where the one before it ended", () => {
  const totals = { claimed: 100, not_in_hours: 40, no_lever: 30, unproven: 10, alone: 20, not_funded: 5, twice: 3,
    stands_funded: 12, net_funded: 0, cost: 0 };
  const s = steps({ status: "ok", totals } as Plan);
  expect(s.map((x) => [x.left, x.width])).toEqual([[0, 100], [60, 40], [30, 30], [20, 10], [0, 20], [15, 5], [12, 3], [0, 12]]);
  expect(steps({ status: "no_fit", totals } as Plan)).toHaveLength(5);
});

test("money and lists read well", () => {
  expect([usd(-1234.4), usd(-0.2), short(9_850_000), short(-76_714), short(999_700)]).toEqual(["-$1,234", "$0", "$9.85M", "-$77k", "$1.00M"]);
  expect([amount("ai", 1), amount("funds", 5000)]).toEqual(["1 day", "$5,000"]);
  expect([list([]), list(["a"]), list(["a", "b", "c"])]).toEqual(["", "a", "a, b and c"]);
});
