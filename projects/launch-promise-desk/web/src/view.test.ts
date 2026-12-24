import { describe, expect, it } from "vitest";
import { bestPackage, evaluate } from "./engine";
import { SAMPLE_ESCALATION, sampleBoard } from "./sample";
import type { Board } from "./types";
import { letterFacts, shifts } from "./view";

const board = sampleBoard(new Date(2027, 0, 5));
const facts = (b: Board, id: string) => {
  const r = evaluate(b);
  return letterFacts(b, r, r.deals.find((d) => d.id === id)!, b.deals.find((d) => d.id === id)!, "en");
};

describe("what a letter may say", () => {
  it("lists every missing part of the first release, also those that do not decide the date", () => {
    const taken: Board = { ...board, taken: [{ kind: "later", deal: "bluedome", item: "channel:voice" }] };
    const f = facts(taken, "bluedome");
    expect(f.needs.map((n) => n.name)).toEqual(["Hosting inside Uzbekistan", "Uzbek chat"]);
    expect(f.later.map((l) => l.name)).toEqual(["voice"]);
    expect(f.others).not.toContain("Blue Dome Insurance");
  });
  it("offers no date when there is none", () => {
    expect(facts(board, "registry")).toMatchObject({ verdict: "blocked", date: null });
  });
});

it("tells the story the guided path promises", () => {
  // By hand: Steppe is 23 days late, 5 started weeks at 18,000. Three deals walk away: 45% of 180,000, 70% of 90,000, 30% of 380,000.
  expect(evaluate(board).total).toBe(5 * 18000 + 81000 + 63000 + 114000);
  expect(evaluate(board).total).toBe(348000);
  expect(bestPackage(board).moves.some((m) => m.kind === "partner")).toBe(false);
  const hit: Board = { ...board, fires: [{ id: "f", ...SAMPLE_ESCALATION }] };
  expect(bestPackage(hit)).toMatchObject({ before: 540000, after: 253500 });
  expect(bestPackage(hit).moves.some((m) => m.kind === "partner")).toBe(true);
});

it("reports only the dates that moved", () => {
  const before = evaluate(board);
  expect(shifts(before, before)).toEqual([]);
  const after = evaluate({ ...board, fires: [{ id: "f", customer: "Live", what: "", skill: "language", days: 7 }] });
  expect(shifts(before, after).map((s) => s.id)).toEqual(["bluedome", "steppe", "apricot", "juniper"]);
});
