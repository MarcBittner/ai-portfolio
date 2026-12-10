import { runEval } from "../lib/evalset";

it("feedback reader does not regress", () => {
  const { rows } = runEval();
  console.table(rows);
  const sum = (k: "expected" | "found" | "wrong") => rows.reduce((n, r) => n + r[k], 0);
  expect(sum("found") / sum("expected")).toBeGreaterThanOrEqual(0.7);
  expect(sum("wrong")).toBeLessThanOrEqual(2);
});
