import { describe, expect, it } from "vitest";
import type { Decision, Finding, Portfolio } from "./types";
import { addAgreement, lanes, money, reply, signed, sorted, verdict, weekDate } from "./view";

const d = (id: string, status: string, worth_k = 1, start_week: number | null = null) =>
  ({ id, status, worth_k, start_week }) as Decision;
const empty = { replies: [], agreements: [], tables: [] } as unknown as Portfolio;
const ask = { agreement: "a", rule: "train" } as Finding;

describe("plan view", () => {
  it("says the verdict in one line", () => {
    expect(verdict([d("a", "start"), d("b", "later"), d("c", "late"), d("e", "stop")])).toBe("Go ahead with 2, hold 1 and stop 1");
    expect(verdict([])).toBe("Go ahead with 0");
  });
  it("puts work to start first and forbidden work last", () => {
    expect(sorted([d("x", "stop"), d("l", "later", 1, 6), d("m", "later", 1, 3), d("s", "start", 1, 1)]).map((x) => x.id))
      .toEqual(["s", "m", "l", "x"]);
  });
  it("writes money and dates", () => {
    expect([money(90), money(1480), money(2000), signed(-40), signed(0)]).toEqual(["$90k", "$1.48m", "$2.0m", "-$40k", "no change"]);
    expect([weekDate("2027-01-04", 1), weekDate("2027-01-04", 13)]).toEqual(["Jan 4", "Mar 29"]);
  });
  it("keeps one answer per request and can take it back", () => {
    const refused = reply(reply(empty, "w", ask, "granted"), "w", ask, "refused");
    expect(refused.replies).toEqual([{ work: "w", agreement: "a", rule: "train", answer: "refused" }]);
    expect(reply(refused, "w", ask, null).replies).toEqual([]);
  });
  it("gives each added agreement its own table", () => {
    const [one] = addAgreement(empty, "New");
    const [two, id] = addAgreement(one, "Newer");
    expect(id).toBe("added-2");
    expect(two.tables.map((t) => t.agreements)).toEqual([["added-1"], ["added-2"]]);
  });
  it("puts overlapping bars on separate lines", () => {
    expect(lanes([{ from: 1, to: 5 }, { from: 5, to: 8 }, { from: 6, to: 9 }]).map((l) => l.length)).toEqual([2, 1]);
  });
});
