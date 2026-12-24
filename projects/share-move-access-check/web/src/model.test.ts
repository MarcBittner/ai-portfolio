import { expect, test } from "vitest";
import { cell, last, rows, type Folder } from "./model";

const folder = (part: Partial<Folder>): Folder => ({ path: "S:\\HR", depth: 0, unique: true, wide: false, editors: 0, today: "0", target: "0", after: "0", labels: [], files: 0, grants: [], ...part });

test("a cell says who gains, who loses and who was closed out on purpose", () => {
  const f = folder({ today: "01211", target: "01201", after: "11101" });
  expect([0, 1, 2, 3, 4].map((i) => cell(f, i).kind)).toEqual(["more", "same", "less", "closed", "same"]);
});

test("a long share keeps the folders that change", () => {
  const many = Array.from({ length: 150 }, (_, i) => folder({ path: `S:\\${i}`, after: i === 140 ? "1" : "0" }));
  expect(rows(many).map((f) => f.path)).toEqual(["S:\\140"]);
  expect(rows(many.map((f) => ({ ...f, after: "0" })))).toHaveLength(100);
  expect(rows(many.slice(0, 20))).toHaveLength(20);
});

test("the last part of a path", () => {
  expect(last("S:\\HR\\Reviews 2025")).toBe("Reviews 2025");
  expect(last("S:")).toBe("S:");
});
