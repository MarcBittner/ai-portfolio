import { expect, test } from "vitest";
import type { Cell, Report } from "./types";
import { cellText, effect, limit, look, merge, peopleByTrouble } from "./view";

const cell = (c: Partial<Cell>): Cell => ({ breach: 0, missing: 0, allowed: 0, seen: 0, walled: false, docs: [], ...c });

test("a breach outranks missing access, and a working wall is shown as one", () => {
  expect(look(cell({ breach: 1, missing: 3 }))).toBe("breach");
  expect(cellText(cell({ breach: 1, missing: 3 }))).toEqual(["1 breach", "3 missing"]);
  expect(cellText(cell({ walled: true }))).toEqual(["walled off"]);
  expect(cellText(cell({ allowed: 4, seen: 4 }))).toEqual(["4 found"]);
  expect(look(cell({}))).toBe("none");
});

test("a repair that opens documents too early is called out", () => {
  expect(effect(36, 44)).toEqual({ text: "36 → 44, adds 8", tone: "bad" });
  expect(effect(36, 28).tone).toBe("good");
  expect(effect(0, 0).text).toBe("stays at 0");
});

test("people with breaches come first", () => {
  const r = { people: [{ id: "a" }, { id: "b" }, { id: "c" }], workspaces: [{ id: "W" }],
    cells: { "a|W": cell({}), "b|W": cell({ missing: 9 }), "c|W": cell({ breach: 1 }) } } as unknown as Report;
  expect(peopleByTrouble(r).map((p) => p.id)).toEqual(["c", "b", "a"]);
});

test("uploads replace known files, open a saved bundle, and refuse the rest", () => {
  const known = ["users.csv", "walls.csv"];
  const { files, refused } = merge({ "users.csv": "old", "walls.csv": "w" }, [
    { name: "Users.csv", text: "new" },
    { name: "notes.txt", text: "hello" },
    { name: "reproduction.json", text: '{"files":{"walls.csv":"r"}}' },
    { name: "odd.json", text: '{"files":{"passwords.csv":"x"}}' },
  ], known);
  expect(files).toEqual({ "users.csv": "new", "walls.csv": "r" });
  expect(refused).toEqual(["notes.txt", "odd.json"]);
});

test("limits accept only numbers in range", () => {
  expect(limit("2.5", 0, 100)).toBe(2.5);
  expect(limit("", 0, 100)).toBeNull();
  expect(limit("-1", 0, 100)).toBeNull();
});
