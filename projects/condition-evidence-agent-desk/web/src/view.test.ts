import { expect, it } from "vitest";
import type { Run } from "./types";
import { argsText, summary } from "./view";

it("counts suggestions and refusals", () => {
  const run = { proposals: [{}], steps: [{ ok: true }, { ok: false }], ended: "finished" } as unknown as Run;
  expect(summary(run)).toBe("1 suggestion for review. 2 tool calls, 1 refused, finished.");
  expect(argsText({ evidence: ["a", "b"], condition: "ckd" })).toBe("evidence: a, b; condition: ckd");
});
