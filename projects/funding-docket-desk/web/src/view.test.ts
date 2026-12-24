import { describe, expect, it } from "vitest";
import type { DocketFile } from "./types";
import { reason, shortDate } from "./view";

const file = (conditions: unknown) => ({ conditions }) as DocketFile;

describe("docket view", () => {
  it("names the failed check before missing documents", () => {
    expect(reason(file([
      { status: "missing", label: "Property tax bill", checks: [] },
      { status: "review", label: "Homeowners insurance", checks: [{ problem: "Address does not match", ok: false }] },
    ]))).toBe("Address does not match");
  });
  it("lists missing documents", () => {
    expect(reason(file([{ status: "missing", label: "Property tax bill", checks: [] }]))).toBe("Needs property tax bill");
  });
  it("does not shift dates across time zones", () => {
    expect(shortDate("2027-01-01")).toBe("Jan 1");
  });
});
