import { expect, test } from "vitest";
import type { Item, Plan, Setup } from "./types";
import { addItems, cell, compare, day, restore, waiting, withAnswer } from "./view";

const plan = (over: Partial<Plan>) => ({ gives: [], breaches: [], already_late: [], days: [], ...over }) as unknown as Plan;
const item = (id: string, kind: Item["kind"]) => ({ id, kind, title: id }) as Item;

test("a comparison names what came, what went and the missed dates", () => {
  const before = plan({ gives: [{ item: "R3", give: "vendor", weeks: 0, what: "Vendor" }] as Plan["gives"] });
  const after = plan({
    gives: [{ item: "R3", give: "move_launch", weeks: 1, what: "Move" }] as Plan["gives"],
    breaches: [{ item: "P1", what: "Missed" }] as Plan["breaches"],
  });
  expect(compare(before, after)).toEqual({ added: ["Move", "Missed"], dropped: ["Vendor"], before: 0, after: 1 });
});

test("moving a launch by two weeks instead of one counts as a change", () => {
  const move = (weeks: number) => plan({ gives: [{ item: "R1", give: "move_launch", weeks, what: `${weeks}` }] as Plan["gives"] });
  expect(compare(move(1), move(2)).added).toEqual(["2"]);
});

test("a week cell sums days per item and leaves the next Monday out", () => {
  const p = plan({ days: [
    { item: "A", person: "x", date: "2027-01-11", days: 0.8 }, { item: "A", person: "x", date: "2027-01-12", days: 0.4 },
    { item: "B", person: "x", date: "2027-01-18", days: 0.8 }, { item: "C", person: "y", date: "2027-01-11", days: 0.8 },
  ] });
  expect(cell(p, "x", "2027-01-11")).toEqual([{ item: "A", days: 1.2 }]);
});

test("imported rows never take an id that is in use", () => {
  const setup = { items: [item("R1", "review"), item("R3", "review")] } as Setup;
  const rows = [item("row2", "review"), item("row3", "review"), item("row4", "finding")];
  expect(addItems(setup, rows, false).items.map((i) => i.id)).toEqual(["R1", "R3", "R2", "R4", "F1"]);
  expect(addItems(setup, rows, true).items.map((i) => i.id)).toEqual(["R1", "R2", "F1"]);
});

test("changing your mind replaces the earlier answer", () => {
  const no = { item: "R3", give: "light", answer: "refused", weeks: 1 } as const;
  expect(withAnswer([no], { ...no, answer: "agreed" })).toEqual([{ ...no, answer: "agreed" }]);
});

test("a damaged saved plan is ignored", () => {
  expect(restore("{")).toBeNull();
  expect(restore('{"setup":{"items":1},"answers":[]}')).toBeNull();
  expect(restore(null)).toBeNull();
});

test("dates do not shift with the reader's time zone", () => {
  expect(day("2027-01-26")).toBe("Tue 26 Jan");
});

test("a week cell lists the work in the order it is done", () => {
  const p = plan({ days: [
    { item: "LATER", person: "x", date: "2027-01-13", days: 0.8 }, { item: "FIRST", person: "x", date: "2027-01-11", days: 0.8 },
  ] });
  expect(cell(p, "x", "2027-01-11").map((c) => c.item)).toEqual(["FIRST", "LATER"]);
});

test("the first button counts open requests and escalations", () => {
  const gives = [{ agreed: false }, { agreed: true }] as Plan["gives"];
  expect(waiting(plan({ gives, already_late: [{}] as Plan["already_late"] }))).toBe("1 request and 1 escalation");
  expect(waiting(plan({}))).toBe("");
});
