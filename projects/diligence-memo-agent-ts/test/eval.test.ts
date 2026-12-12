import baseline from "@/lib/baseline.json";
import { runEval } from "@/lib/evalrun";

test("eval reproduces the stored baseline exactly", () => {
  expect(runEval("full").rows).toEqual((baseline as { rows: unknown[] }).rows);
});

test("the no_unreadable_check variant is caught by the gate", () => {
  const r = runEval("no_unreadable_check");
  expect(r.gate.passed).toBe(false);
  expect(r.gate.problems.join(" ")).toContain("false-positive rate");
});
