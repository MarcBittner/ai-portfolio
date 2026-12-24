import { expect, test } from "vitest";
import type { Item, Plan, Workspace } from "./types";
import { changes, csv, nextId, removeRequest, weeks } from "./view";

const item = (id: string, status: Item["status"], title = id): Item => ({
  id, title, status, reason: "", members: [id], clicks: 1, views: 0, value: 2, asked: 3,
  hours: { dev: 1, content: 0, claims: 0 }, pinned: false, cost: null, displaces: [], rank: 1,
});
const plan = (worth: number, ...items: Item[]) => ({ items, totals: { month_value: worth } }) as unknown as Plan;

test("an edit is summed up as who came in, who went out and what it did", () => {
  expect(changes(plan(500, item("A", "do"), item("B", "next")), plan(300, item("A", "next"), item("B", "do")), [{ id: "A", title: "Old" }, { id: "B", title: "New" }]))
    .toBe("In: “New”. Out: “Old”. The month is worth $200 less.");
  expect(changes(plan(500, item("A", "do")), plan(500, item("A", "do")), []))
    .toBe("The same jobs stay in the month. Its worth did not change.");
});

test("weekly clicks can be pasted from a sheet or typed", () => {
  expect(weeks("1,200 1,300\n900")).toEqual([1200, 1300, 900]);
  expect(weeks("100, 200,300,40")).toEqual([100, 200, 300, 40]);
  expect(weeks("120,130")).toEqual([120, 130]);
  expect(weeks("")).toEqual([]);
  expect(() => weeks("10 x")).toThrow("numbers");
});

test("a downloaded list cannot carry a formula", () => {
  expect(csv(plan(1, item("A", "do", '=HYPERLINK("x")')))).toContain(`"'=HYPERLINK(""x"")"`);
});

test("removing a request frees the ones that waited for it, and ids are not reused below the highest", () => {
  const ws = { requests: [{ id: "R-01", title: "a", kind: "groundwork" }, { id: "R-09", title: "b", kind: "fix", needs: ["R-01"] }] } as unknown as Workspace;
  expect(removeRequest(ws, "R-01").requests[0].needs).toEqual([]);
  expect(nextId(ws)).toBe("R-10");
});
