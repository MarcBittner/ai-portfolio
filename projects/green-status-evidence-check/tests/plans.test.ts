import { describe, expect, it } from "vitest";
import { readView, writeView } from "../web/plans.js";

describe("the plan in the page address", () => {
  it("comes back the same after a reload", () => {
    const view = { team: "assessment", plans: { assessment: { changes: ["adaptive", "report-export"], platformSlipped: true }, tutoring: { changes: ["dashboard"], platformSlipped: false } } };
    expect(readView(writeView(view))).toEqual(view);
  });
  it("is empty for the sample data as filed", () => {
    expect(writeView({ plans: { assessment: { changes: [], platformSlipped: false } } })).toBe("/");
    expect(readView("?utm=x&cut-=1")).toEqual({ team: undefined, plans: {} });
  });
});
