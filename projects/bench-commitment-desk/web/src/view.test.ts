import { describe, expect, it } from "vitest";
import type { Option, Plan, Row, Schedule } from "./types";
import { dateLines, day, missing, money, newId, shortNames, weekStart } from "./view";

const row = (p: Partial<Row>): Row => ({
  id: "a", label: "A", customer: "A", title: "t", kind: "implementation", date_type: "renewal", due: "2027-04-01", ready_by: "2027-02-01",
  promised: true, finish_week: 4, finish: "2027-01-29", windows_late: 0, lands_on: "2027-04-01", slack_weeks: 1, cost: 0, blocked: [], why: "",
  packages: [], ...p,
});
const sched = (...rows: Row[]): Schedule => ({ engagements: rows, engineers: [], mix: {}, broken: 0 });

describe("dates", () => {
  it("reads ISO dates without a time zone shift", () => {
    expect(day("2027-01-01")).toBe("1 Jan");
    expect(day(null)).toBe("never");
    expect(weekStart("2027-01-04", 13)).toBe("2027-03-29");
  });
  it("shows money", () => expect(money(-3000)).toBe("-$3,000"));
});

describe("dateLines", () => {
  it("tells a broken promise from an internal slip", () => {
    const today = sched(row({}), row({ id: "b", promised: false, date_type: "target" }));
    const shown = sched(
      row({ windows_late: 1, lands_on: "2027-05-01", why: "Ann spends 52 h on X first" }),
      row({ id: "b", promised: false, date_type: "target", windows_late: 2, finish: "2027-02-19" }), row({ id: "c" }));
    const lines = dateLines(shown, today);
    expect(lines.map((l) => l.state)).toEqual(["broken", "slips", "new"]);
    expect(lines[0].text).toBe("moves to 1 May. Ann spends 52 h on X first");
    expect(lines[1].text).toContain("2 weeks late");
  });
  it("warns when a promised date has no spare week", () => {
    expect(dateLines(sched(row({ slack_weeks: 0 })), sched(row({})))[0].state).toBe("tight");
  });
});

it("needs every customer whose date moves to agree", () => {
  const o = { broken: [{ id: "a" }, { id: "b" }] } as Option;
  expect(missing(o, ["a"]).map((b) => b.id)).toEqual(["b"]);
});

it("keeps two pieces of work for one customer apart", () => {
  expect(shortNames([
    { id: "x", customer: "Tide Mutual", title: "Core", kind: "implementation" }, { id: "y", customer: "Tide Mutual", title: "Claims module", kind: "expansion" },
    { id: "z", customer: "Product", title: "Rating harness", kind: "product" }])).toEqual({ x: "Tide core", y: "Tide claims", z: "Rating" });
});

it("gives a pasted ask an id of its own", () => {
  const plan = { committed: [{ id: "fen-rating" }], asks: [] } as unknown as Plan;
  expect(newId(plan, "Fen: Rating!")).toBe("fen-rating-2");
  expect(newId(plan, "???")).toBe("ask");
});
