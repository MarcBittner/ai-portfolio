import { describe, expect, it } from "vitest";
import type { Label, Plan, Product } from "./api";
import { decide, lateGrant, stopWarning, wholeDate } from "./view";

const label: Label = {
  table: "c.s.t", column: "code", categories: ["PHI"], source: "lineage", origin: "c.s.m.code", steward: "Records, medical",
};

describe("decide", () => {
  it("adds an accepted row at the end", () => {
    const out = decide("data_product,table,column,category,status,steward\nP,c.s.t,id,None,Accepted,x", "P", label, "PHI");
    expect(out.split("\n").slice(-2)).toEqual(['P,c.s.t,code,PHI,Accepted,"Records, medical"', ""]);
  });

  it("follows the column order of the reader's own export", () => {
    const out = decide("status,column,table,extra,category,steward,data_product\r\n", "P", { ...label, steward: "" }, "None");
    expect(out.trimEnd().split("\n").pop()).toBe("Accepted,code,c.s.t,,None,Data steward,P");
  });
});

it("a late grant goes to the schema of the product on screen", () => {
  const sql = lateGrant("SELECT;\n\n", { tables: ["c.gold.t", "c.x.y"] } as Product);
  expect(sql).toBe("SELECT;\nGRANT USE SCHEMA, SELECT ON SCHEMA c.gold TO `late_project_team`;\n");
});

it("waits until a typed date is whole", () => {
  expect(["", "0002-04-01", "0202-04-01", "2027-04-01"].map(wholeDate)).toEqual([false, false, false, true]);
});

it("warns only at a step that cuts an approved reader", () => {
  const plan = { steps: [{ cut: ["b gets an error"] }, { cut: [] }] } as unknown as Plan;
  expect(stopWarning(plan, 1)).toBe("Do not stop here: b gets an error.");
  expect(stopWarning(plan, 2)).toBeNull();
});
