import { describe, expect, it } from "vitest";
import type { Book, Break, Rules, Summary } from "./types";
import { changed, entriesCsv, money, note, table } from "./words";

const live: Rules = { double: "none", team: "tool", key: "none", cancelled: "ignore", later_trips: "expense", equipment: "merchant", merchants: { Air: "6210" } };
const draft: Rules = { ...live, double: "matched", merchants: { Soft: "6110", Air: "6210" } };
const book: Book = { today: "2027-01-05", period: "2026-12", accounts: [], people: [], cards: [], bookings: [], ledger: [], equipment_limit: 250000, live, draft };
const fault = (cause: Break["cause"], ref: string, amount: number): Break => ({ cause, ref, refs: [ref], amount, period: "2026-12" });
const sum = (now: Break[], then: Break[], more: Partial<Summary> = {}): Summary =>
  ({ now: { spend: 1000, earlier: 0, breaks: now }, trial: { spend: 400, earlier: 0, breaks: then, fresh: [], entries: [], safe_to_repeat: false }, teams: [], ready: false, options: {}, unmapped: [], ...more });

describe("the fault table", () => {
  it("counts a fault that only the draft makes as new", () => {
    const rows = table(sum([fault("trip_twice", "T1", 500)], [fault("missing", "C2", -200)]));
    expect(rows.map((r) => [r.cause, r.now.length, r.then.length, r.fresh])).toEqual([["trip_twice", 1, 0, 0], ["missing", 0, 1, 1]]);
  });
});

describe("rules", () => {
  it("lists what differs from the live rules, whatever the order of merchants", () => {
    expect(changed(live, draft)).toEqual(["double", "merchants"]);
    expect(changed(draft, { ...draft, merchants: { Air: "6210", Soft: "6110" } })).toEqual([]);
  });
});

describe("the note", () => {
  it("does not promise a clean month while faults are left", () => {
    const text = note(book, sum([fault("trip_twice", "T1", 500)], [fault("missing", "C2", -200)]));
    expect(text).toContain("1 fault would be left, and a run that is sent again would post twice");
    expect(text).toContain("- Accounts for Soft (6110)");
  });
  it("says how much of a clean month corrects an earlier one", () =>
    expect(note(book, sum([], [], { now: { spend: 2131635, earlier: -48620, breaks: [] } }))).toContain("Spend: $21,316.35, with -$486.20 of corrections for an earlier, locked month."));
  it("does not say that nothing is posted after half a batch arrived", () => {
    const half = { ...book, ledger: [{ ref: "C1", key: "fix:C1:1", run: "", period: "2026-12", account: "6210", team: "Ops", amount: -500 }] };
    const text = note(half, sum([fault("trip_twice", "T1", 500)], [], { ready: true }));
    expect(text).toContain("1 correcting entry is in the ledger already.");
    expect(text).not.toContain("Nothing is posted");
  });
});

describe("files and money", () => {
  it("writes cents exactly", () => expect([money(-123456789), money(5)]).toEqual(["-$1,234,567.89", "$0.05"]));
  it("splits debit and credit, and disarms a formula in a team name", () => {
    const csv = entriesCsv([{ ref: "C1", key: "fix:C1:1", period: "2026-12", locked: "2026-11", net: -500, lines: [{ account: "6210", team: "=Sales", amount: -500 }, { account: "2100", team: "Ops, East", amount: 500 }] }]);
    expect(csv.split("\n").slice(1)).toEqual(['fix:C1:1,2026-12,6210,\'=Sales,,5.00,C1,"Corrects 2026-11, which is locked"', 'fix:C1:1,2026-12,2100,"Ops, East",5.00,,C1,"Corrects 2026-11, which is locked"']);
  });
});
