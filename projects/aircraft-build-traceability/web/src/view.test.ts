import { expect, test } from "vitest";
import type { Unit } from "./types";
import { describe, nextStep, openNcr } from "./view";

const unit = {
  released_by: null,
  steps: [{ seq: 1, signed_by: "TECH-14" }, { seq: 2, signed_by: null }],
  ncrs: [{ id: 1, seq: 2, disposition: null }],
} as unknown as Unit;

test("next step is the first unsigned one, and none once released", () => {
  expect(nextStep(unit)?.seq).toBe(2);
  expect(nextStep({ ...unit, released_by: "QA-03" })).toBeUndefined();
});

test("open NCR is found by step", () => {
  expect(openNcr(unit, 2)?.id).toBe(1);
  expect(openNcr(unit, 1)).toBeUndefined();
});

test("history detail reads as words and skips empty values", () => {
  const event = { detail: { msg_id: "SQ-201", value: null, units: [] } };
  expect(describe(event as never)).toBe("msg id: SQ-201");
});
