import { expect, test } from "vitest";
import type { Person, Team } from "./types";
import { actionFor, byUrgency, decisionsToSend, failuresText, missingReason, scale, signed, targetsFor } from "./view";

const team = (name: string, advice: Team["advice"], over: Partial<Team> = {}): Team => ({
  team: name, scope: 2, from: "Half the team", to: "", advice, why: "", advice_before_loans: advice, gates: [],
  options: { [advice]: { to: "", need: 1, covered: 1, short: 0, extra_failures: 0 } },
  compare: { raw_ai: 1, raw_hand: 1, raw_gap: -3, gap: 7, low: 2, high: 12, ai_matched: 1, hand_matched: 1, ai_unmatched: 0,
    too_young: 0, cycle_ai: null, cycle_hand: null, cells: [] },
  skimmed_pct: 0, unreviewed_high_risk: [], changes_per_week: 1, areas: [], ...over });

test("teams to narrow come first, and a loan does not move a row", () => {
  const rescued = team("C", "hold", { advice_before_loans: "narrow" });
  expect(byUrgency([team("A", "widen"), team("B", "hold"), rescued]).map((t) => t.team)).toEqual(["C", "B", "A"]);
});

test("the gap scale is even around zero and holds every interval", () => {
  const { x, reach } = scale([team("A", "hold")], 5, 300);
  expect([reach, x(0), x(15), x(-15)]).toEqual([15, 150, 300, 0]);
});

test("a reviewer is offered other teams' areas they know, neediest first", () => {
  const area = (a: string, short: number) => ({ area: a, today: 1, need: 1, short, after_widening: 1, short_after_widening: 0, readers: [] });
  const p = { team: "Own", areas: ["x", "y"] } as unknown as Person;
  const teams = [team("Own", "hold", { areas: [area("x", 9)] }), team("T", "hold", { areas: [area("x", 1), area("y", 3), area("z", 8)] })];
  expect(targetsFor(p, teams).map((t) => t.area)).toEqual(["y", "x"]);
});

test("going against the advice needs a reason; a choice that is no longer possible falls back", () => {
  const t = team("A", "hold", { options: { hold: {} as never, widen: {} as never } });
  expect(missingReason(t, undefined)).toBe(false);
  expect(missingReason(t, { action: "widen", reason: "because" })).toBe(true);
  expect(missingReason(t, { action: "widen", reason: "agreed with the lead" })).toBe(false);
  expect(actionFor(t, { action: "narrow", reason: "" })).toBe("hold");
});

test("signs are words a reader can trust", () => {
  expect([signed(-1.2), signed(0), signed(9), signed(null)]).toEqual(["−1.2", "0.0", "+9.0", "–"]);
  expect([failuresText(3.6), failuresText(-1), failuresText(0), failuresText(null)])
    .toEqual(["3.6 more", "1 fewer", "about the same", "cannot be judged"]);
});

test("a call that is no longer possible is not sent, so the note can still be drafted", () => {
  const top = team("A", "hold", { options: { hold: {} as never } });
  const free = team("B", "hold", { options: { hold: {} as never, widen: {} as never } });
  const d = { action: "widen" as const, reason: "agreed with the lead" };
  expect(decisionsToSend([top, free], { A: d, B: d, Gone: d })).toEqual({ B: d });
});
