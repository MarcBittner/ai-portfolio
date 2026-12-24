import { describe, expect, it } from "vitest";
import { readBoard } from "./board";
import { evaluate } from "./engine";
import { freshSample, sampleBoard } from "./sample";

const sample = () => JSON.parse(JSON.stringify(sampleBoard(new Date(2027, 0, 5))));
const errors = (change: (b: any) => void) => {
  const b = sample();
  change(b);
  const r = readBoard(JSON.stringify(b));
  return "errors" in r ? r.errors.join(" | ") : "accepted";
};

describe("a loaded board", () => {
  it("survives a round trip with the same answer", () => {
    const r = readBoard(JSON.stringify(sample()));
    expect("board" in r && evaluate(r.board).total).toBe(evaluate(sample()).total);
  });
  it.each([
    ["not JSON", "this is not a board"], ["a list", "[]"], ["null", "null"], ["empty", "{}"],
  ])("refuses %s", (_, text) => expect("errors" in readBoard(text)).toBe(true));
  it.each<[string, (b: any) => void, string]>([
    ["an impossible date", (b) => (b.deals[0].askedDate = "2027-02-30"), "Saltwind Parcel: askedDate"],
    ["a negative penalty", (b) => (b.deals[0].penaltyPerWeek = -5), "penaltyPerWeek"],
    ["text where a number belongs", (b) => (b.deals[1].value = "lots"), "value"],
    ["an unknown country", (b) => (b.deals[1].market = "xx"), 'country "xx"'],
    ["two customers with one id", (b) => (b.deals[1].id = b.deals[0].id), "used twice"],
    ["a launch with no channel", (b) => (b.deals[1].channels = []), "at least one channel"],
    ["nine customers", (b) => (b.deals = Array.from({ length: 9 }, (_, i) => ({ ...b.deals[0], id: `d${i}` }))), "at most 8"],
    ["an endless escalation", (b) => (b.fires = [{ id: "f", customer: "X", what: "", skill: "language", days: 1e9 }]), "days"],
    ["more passed than tested", (b) => (b.capabilities[0].evidence.passed = 700), "passed"],
    ["a second release of a part nobody asked for", (b) => (b.deals[0].canFollow = [{ item: "foo", price: 1 }]), 'Saltwind Parcel: "foo"'],
    ["a name the letter service would refuse", (b) => (b.deals[0].name = "x".repeat(81)), "1 to 80"],
    ["a partner with no skill", (b) => (b.partners[0].skill = "magic"), "skill"],
  ])("refuses %s and says where", (_, change, want) => expect(errors(change)).toContain(want));
  it("drops changes that point at nothing", () => {
    const b = sample();
    b.taken = [{ kind: "decline", deal: "ghost" }, { kind: "later", deal: "bluedome", item: "channel:voice" }];
    const r = readBoard(JSON.stringify(b));
    expect("board" in r && r.board.taken).toHaveLength(1);
  });
  it("takes the same change only once", () => {
    const b = sample();
    b.taken = [0, 1].map(() => ({ kind: "later", deal: "bluedome", item: "channel:voice" }));
    const r = readBoard(JSON.stringify(b));
    expect("board" in r && r.board.taken).toHaveLength(1);
  });
  it("starts an untouched sample in the current week, and leaves an edited board alone", () => {
    const later = new Date(2027, 1, 10);
    expect(freshSample(sample(), later).asOf).toBe("2027-02-08");
    const edited = { ...sample(), overrunPct: 30 };
    expect(freshSample(edited, later)).toEqual(edited);
  });
});
