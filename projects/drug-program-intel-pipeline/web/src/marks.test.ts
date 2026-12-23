import { expect, test } from "vitest";
import { marks } from "./marks";

test("highlights each term and keeps the text whole", () => {
  const parts = marks("QBX-210 is a GLP-1 receptor agonist", ["GLP-1 receptor", "QBX-210", ""]);
  expect(parts.filter((p) => p.hit).map((p) => p.text)).toEqual(["QBX-210", "GLP-1 receptor"]);
  expect(parts.map((p) => p.text).join("")).toBe("QBX-210 is a GLP-1 receptor agonist");
});
