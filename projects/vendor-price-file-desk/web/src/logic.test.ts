import { expect, test } from "vitest";
import { costReason, filterRows, percent, trace, WHY } from "./logic";
import type { CostQuestion, Row, Steps } from "./types";

const steps: Steps = {
  file_cost: "84.00", carton: 2, cost: "42.00", freight: "10.00", landed: "52.00", markup: "2.10", marked: "109.20",
  map: null, list: "119", sale: 0, after_sale: "119.00", price: "119", margin: "56.3",
};

test("a carton price is traced step by step", () => {
  expect(trace(steps, false).map((s) => s.value)).toEqual(["$84.00", "$42.00", "$52.00", "$109.20", "$119.00"]);
});

test("the trace says when MAP stops a sale", () => {
  const t = trace({ ...steps, carton: 1, map: "115.00", sale: 20, after_sale: "95.20", price: "119" }, false);
  expect(t.at(-1)).toEqual({ label: "MAP stops the sale, up to the next 9", value: "$119.00" });
});

test("each reason that holds a row has short words for the table", () => {
  for (const r of ["cost_move", "map_move", "two_costs", "two_cartons", "two_maps", "no_cost", "no_carton", "sku_unclear", "thin_margin"])
    expect(WHY[r]).toBeTruthy();
});

test("changes are written with their sign", () => {
  expect([percent("1.040"), percent("0.915"), percent("1.000")]).toEqual(["+4.0%", "-8.5%", "0.0%"]);
});

test("the reason for a column names the exact matches and the lack of them", () => {
  const col = { rows: 89, sales30_gap: null, up: 0, down: 0 };
  const q = {
    id: "cost", open: true, by: "", answer: "Drop Ship", recommended: "Drop Ship", saved: "Dealer Cost", examples: [], singles: true,
    columns: [{ ...col, name: "Stocking", same: 0, median: "0.915" }, { ...col, name: "Drop Ship", same: 22, median: "1.040" }, { ...col, name: "MSRP", same: 0, median: "3.1" }],
  } satisfies CostQuestion;
  expect(costReason(q)).toBe("22 rows in Drop Ship repeat last month's cost to the cent. No row in Stocking does.");
});

test("rows are found by the SKU in the file as well as ours", () => {
  const row = { line: 4, sku: "0048213", file_sku: "48213", name: "Rug", state: "same", reason: "" } as Row;
  const other = { ...row, sku: "A1", file_sku: "a1" };
  expect(filterRows([row, other], "repaired", "")).toEqual([row]);
  expect(filterRows([row, other], "all", " 48213 ")).toEqual([row]);
});
