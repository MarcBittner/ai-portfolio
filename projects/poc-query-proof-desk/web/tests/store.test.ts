import { expect, it } from "vitest";
import { fresh, revive } from "../src/store";

it("restores a saved state and refuses a damaged one", () => {
  const s = fresh();
  s.work.course.query = "SELECT name FROM employees WHERE id = 'E01'";
  expect(revive(JSON.stringify(s))).toEqual(s);
  for (const bad of [null, "", "{", "{}", JSON.stringify({ ...s, work: {} }), JSON.stringify({ ...s, csvs: { ...s.csvs, changes: 4 } }),
    JSON.stringify({ ...s, date: "yesterday" }), JSON.stringify({ ...s, csvs: { ...s.csvs, employees: "broken" } })]) expect(revive(bad)).toEqual(fresh());
});
