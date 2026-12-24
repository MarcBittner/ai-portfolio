import { describe, expect, it } from "vitest";
import type { Item, Person, Plan } from "./types";
import { day, freshId, mondayOf, outcome, readPlan, removeItem, removePerson, setWeek, shift, spot, weekKind, weeks } from "./view";

const item = (id: string, after: string[] = []): Item => ({
  id, title: id, due: "2027-02-01", fixed: false, asked_by: "", why: "", state: "committed",
  tasks: [{ id: `${id}1`, title: "t", discipline: "Data", hours: 5, after, assignee: "a" }],
});
const person: Person = { id: "a", name: "A", role: "", focus: 6, skills: {}, out: [], oncall: ["2027-01-11"] };

describe("dates on the track", () => {
  it("places a date in proportion and keeps outside dates on the edge", () => {
    expect(spot("2027-01-21", "2027-01-11", "2027-01-31")).toBe(50);
    expect(spot("2026-01-01", "2027-01-11", "2027-01-31")).toBe(0);
    expect(spot("2029-01-01", "2027-01-11", "2027-01-31")).toBe(100);
  });
  it("names days and finds Mondays without the reader's time zone", () => {
    expect(day("2027-02-05")).toBe("5 Feb");
    expect(day(null)).toBe("no date");
    expect(mondayOf("2027-01-17")).toBe("2027-01-11");
    expect(weeks("2027-01-25", 2)).toEqual(["2027-01-25", "2027-02-01"]);
  });
});

describe("the saved plan", () => {
  it("is used when whole and dropped when it is broken or old", () => {
    const plan = { start: "2027-01-11", people: [person], items: [item("x")], freezes: [], holidays: [], pairings: [], partners: [] };
    expect(readPlan(JSON.stringify(plan))).toEqual(plan);
    for (const bad of [null, "", "{", "{}", "[]", "7", JSON.stringify({ ...plan, items: [{}] }), JSON.stringify({ ...plan, people: [null] })])
      expect(readPlan(bad)).toBeNull();
  });
});

describe("plan edits", () => {
  it("changes rank by one and stops at both ends", () => {
    const items = [item("x"), item("y")];
    expect(shift(items, "y", -1).map((i) => i.id)).toEqual(["y", "x"]);
    expect(shift(items, "x", -1)).toBe(items);
  });
  it("gives a week exactly one meaning", () => {
    const away = setWeek(person, "2027-01-11", "out");
    expect(weekKind(away, "2027-01-11")).toBe("out");
    expect(away.oncall).toEqual([]);
    expect(weekKind(setWeek(away, "2027-01-11", "working"), "2027-01-11")).toBe("working");
  });
  it("removes an item or a person together with everything that points at them", () => {
    const plan = {
      items: [item("x"), item("y", ["x1", "x"])], people: [person], partners: [{ item: "x", discipline: "Data" }],
      pairings: [{ discipline: "Data", mentor: "b", learner: "a" }],
    } as unknown as Plan;
    const less = removeItem(plan, "x");
    expect(less.items[0].tasks[0].after).toEqual([]);
    expect(less.partners).toEqual([]);
    const alone = removePerson(plan, "a");
    expect(alone.pairings).toEqual([]);
    expect(alone.items[0].tasks[0].assignee).toBeNull();
  });
  it("never hands out an id that is in use", () => {
    expect(freshId(["ask-1", "ask-2-1"], "ask")).toBe("ask-3");
  });
});

it("says one day in the singular", () => {
  const row = { ...item("x"), ship: null, why: [], status: "late" as const, late_days: 1 };
  expect(outcome(row)).toBe("1 working day late");
});
