import { describe, expect, it } from "vitest";
import { listed, money, moveDays, moves, newId, restore, withAcceptance, withoutApp } from "./state";
import type { Board, State } from "./types";

const start: State = {
  today: "2027-01-11", limits: { engineer: 1, security: 1, support: 1 }, rates: { staff: 1, engineer: 1, unmeasured: 50 },
  approved_hosts: [], acceptances: [], pins: [], forms: {}, sources: {}, added: [],
};
const board = (...rows: [string, string][]) => ({ rows: rows.map(([id, decision]) => ({ id, name: id, decision })) }) as unknown as Board;

describe("state", () => {
  it("moves the date over a month end", () => expect(moveDays("2027-01-11", 30)).toBe("2027-02-10"));
  it("ignores saved work it cannot read", () => {
    expect(restore("{broken", start)).toBeNull();
    expect(restore('{"today":"2027-01-11"}', start)).toBeNull();
    expect(restore(JSON.stringify({ ...start, pins: {} }), start)).toBeNull();
    expect(restore(JSON.stringify({ ...start, pins: ["a"] }), start)?.pins).toEqual(["a"]);
  });
  it("keeps one acceptance for each check", () => {
    const a = { app: "x", control: "QA-1", approver: "head", until: "2027-01-12", instead: "", covers: [] };
    const s = withAcceptance(withAcceptance(start, a), { ...a, until: "2027-02-01" });
    expect(s.acceptances.map((x) => x.until)).toEqual(["2027-02-01"]);
  });
  it("removes every trace of an app", () => {
    const form = { id: "mine-1" } as State["added"][number]["form"];
    const s = withoutApp({ ...start, added: [{ form, files: {} }], pins: ["mine-1"], forms: { "mine-1": {} } }, "mine-1");
    expect(s).toEqual(start);
    expect(newId({ ...start, added: [{ form, files: {} }] })).toBe("mine-2");
  });
  it("reports only decisions that moved", () => {
    expect(moves(null, board(["a", "take"]))).toEqual([]);
    expect(moves(board(["a", "take"], ["b", "wait"]), board(["a", "wait"], ["b", "wait"], ["c", "take"])))
      .toEqual([{ name: "a", from: "Take this cycle", to: "Wait" }]);
  });
  it("writes lists and money", () => {
    expect(listed(["a", "b", "c"])).toBe("a, b and c");
    expect(money(-4310)).toBe("-$4,310");
  });
});
