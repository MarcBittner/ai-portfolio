import { describe, expect, it } from "vitest";
import { evaluate } from "./engine";
import { sampleBoard } from "./sample";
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

it("reports only the dates that moved", () => {
  const before = evaluate(board);
  expect(shifts(before, before)).toEqual([]);
  const after = evaluate({ ...board, fires: [{ id: "f", customer: "Live", what: "", skill: "language", days: 7 }] });
  expect(shifts(before, after).map((s) => s.id)).toEqual(["bluedome", "steppe", "apricot", "juniper"]);
});
