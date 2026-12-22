import { describe, expect, it } from "vitest";
import type { Row, Totals } from "./api";
import { problem, unsafePods } from "./view";

const row: Row = {
  request_id: "A", patient: "B", outcome: "delivered", note: "", attempts: 1, wrong_patient: false,
  extra_fields: [], exposed: [], payload: null,
};

describe("problem", () => {
  it("puts a wrong patient first", () => {
    expect(problem({ ...row, wrong_patient: true, note: "x" })).toBe("Another patient's record was sent");
  });
  it("is empty for a clean row", () => expect(problem(row)).toBe(""));
});

it("counts unsafe pods", () => {
  expect(unsafePods([{ safe: true } as Totals, { safe: false } as Totals])).toBe(1);
});
