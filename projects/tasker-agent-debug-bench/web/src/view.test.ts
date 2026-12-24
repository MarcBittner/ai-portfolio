import { describe, expect, it } from "vitest";
import type { Result, StepId } from "./types";
import { day, diagnosis, list, marks, newest } from "./view";

const names = { read: "Read", date: "Date", route: "Office", plan: "Plan", gate: "Gate" } as Record<StepId, string>;
const result = (r: Partial<Result>) => ({ status: "wrong", broken: [], faults: [], shows_in: null, ...r }) as Result;

describe("diagnosis", () => {
  it("names the cause, not the step where the error shows", () => {
    expect(diagnosis(result({ broken: ["read"], shows_in: "plan" }), names))
      .toBe("The error shows in step 4 (Plan), but step 1 (Read) made it.");
  });
  it("says when one repair is not enough", () => {
    expect(diagnosis(result({ broken: ["read", "route"], shows_in: "plan" }), names)).toContain("Two separate faults");
  });
  it("says when the outcome is right by luck", () => {
    expect(diagnosis(result({ status: "luck", faults: ["read", "date"] }), names)).toContain("cancel out");
  });
});

describe("marks", () => {
  it("marks both dates and loses no text", () => {
    const memo = "Suspense: 29 January. Changed to 21 January.";
    const parts = marks(memo, "29 January", "21 January");
    expect(parts.map((p) => p.text).join("")).toBe(memo);
    expect(parts.filter((p) => p.mark).map((p) => [p.text, p.mark])).toEqual([["29 January", "said"], ["21 January", "right"]]);
  });
  it("marks one place once, and copes with words that are not there", () => {
    expect(marks("due 8 days", "8 days", "8 days").filter((p) => p.mark)).toHaveLength(1);
    expect(marks("due 8 days", "9 days", null)).toEqual([{ text: "due 8 days" }]);
  });
});

it("formats days without time zone trouble", () => {
  expect(day("2027-01-01", true)).toBe("1 Jan 2027");
  expect(day(null)).toBe("none");
});
it("joins lists", () => expect(list(["a", "b", "c"])).toBe("a, b and c"));
it("compares versions as numbers", () => expect(newest(["1.4.9", "1.4.10", "1.4.2"])).toBe("1.4.10"));
