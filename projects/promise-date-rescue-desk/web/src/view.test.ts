import { expect, test } from "vitest";
import type { Plan } from "./types";
import { awayRows, axis, day, firstWorkday, newId, percent, record, removeHandover, removeItem, renamePerson, withAway, withSample } from "./view";

const item = (id: string, more = {}) => ({ id, title: id, promise: "p", area: "x", owner: "A", reviewer: "B", days: 1, after: [] as string[], handover: null as string | null, cut: null, ...more });
const plan = {
  today: "2027-01-11", people: [{ name: "A", knows: [], away: [{ start: "2027-01-12", end: "2027-01-13", why: "leave" }] }, { name: "B", knows: [], away: [] }],
  support: [{ monday: "2027-01-11", person: "A" }], promises: [], handovers: [{ id: "h", what: "w", team: "t", due: "2027-01-12", arrived: false, workaround: null }],
  items: [item("one", { handover: "h" }), item("two", { after: ["one"] })],
} as unknown as Plan;

test("dates read the same in every time zone", () => {
  expect(day("2027-02-17")).toBe("Wed 17 Feb");
});

test("a new name follows through to the work and the rota", () => {
  const next = renamePerson(plan, 0, "Ada");
  expect(next.items[0].owner).toBe("Ada");
  expect(next.support[0].person).toBe("Ada");
});

test("typing through another person's name does not merge the two", () => {
  const same = renamePerson(plan, 0, "B");
  expect(same.items[0].owner).toBe("A");
});

test("what is removed leaves no loose ends", () => {
  expect(removeItem(plan, 0).items[0].after).toEqual([]);
  expect(removeHandover(plan, 0).items[0].handover).toBeNull();
});

test("days away survive the round trip through the table", () => {
  expect(withAway(plan, awayRows(plan))).toEqual(plan);
});

test("the record counts late handovers only", () => {
  expect(record([0, 0, 1, 2], "own")).toBe("late in 2 of 4 past handovers, by up to 2 days");
  expect(record([-1, 0], "own")).toBe("on time in all 2 past handovers");
});

test("new ids are free", () => {
  expect(newId(["n1", "n3"], "n")).toBe("n4");
});

test("the axis keeps every mark inside", () => {
  const at = axis({ promises: [{ due: "2027-01-20", late: null }] } as never, "2027-01-11");
  expect(at("2027-01-11")).toBe(0);
  expect(at(null)).toBe(100);
  expect(at("2027-01-20")).toBeLessThan(100);
});

test("a forecast is never shown as certain", () => {
  expect([0, 1, 64, 99, 100].map(percent)).toEqual(["<1%", "1%", "64%", "99%", ">99%"]);
});

test("a list of one's own starts on the next working day, by the visitor's calendar", () => {
  expect(firstWorkday(new Date(2027, 2, 3, 23, 30))).toBe("2027-03-03");
  expect(firstWorkday(new Date(2027, 2, 6))).toBe("2027-03-08");
  expect(firstWorkday(new Date(2027, 2, 7))).toBe("2027-03-08");
});

test("going back to the sample keeps the visitor's plan for undo", () => {
  const sample = { ...plan, today: "2027-01-18" };
  expect(withSample({ plan, past: [], promise: "p" }, sample).past).toEqual([plan]);
  expect(withSample({ plan: sample, past: [plan], promise: "p" }, { ...sample }).past).toEqual([plan]);
  expect(withSample(null, sample).past).toEqual([]);
});
