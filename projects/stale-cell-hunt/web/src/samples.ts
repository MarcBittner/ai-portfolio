import orders1 from "./patches/orders-1.ts?raw";
import orders2 from "./patches/orders-2.ts?raw";
import orders3 from "./patches/orders-3.ts?raw";
import orders4 from "./patches/orders-4.ts?raw";
import stock1 from "./patches/stock-1.ts?raw";
import stock2 from "./patches/stock-2.ts?raw";
import { Sheet } from "./sheet";
import { parseSchema } from "./schema";
import type { Edit, Rows, Rule, Value } from "./types";

export type OwnTest = { name: string; edits: Edit[]; cell: [table: string, row: number, column: string]; value: Value };
export type Sample = {
  id: string;
  title: string;
  schema: string;
  versions: { code: string; repair: string; note: string }[];
  rows: Rows;
  tests: OwnTest[];
};

const set = (table: string, row: number, column: string, value: Value): Edit => [{ do: "set", table, row, column, value }];

export const SAMPLES: Sample[] = [
  {
    id: "orders",
    title: "Orders and customers",
    schema: `Customers
  name      text
  region    text
  discount  number
  spent     = SUM(Orders.amount WHERE customer = $id)
  tax       = $spent * FIRST(Rates.percent WHERE region = $region) / 100

Orders
  customer  -> Customers
  qty       number
  price     number
  amount    = $qty * $price * (1 - $customer.discount / 100)

Rates
  region    text
  percent   number
`,
    versions: [
      { code: orders1, repair: "", note: "" },
      { code: orders2, repair: "Also refresh the row it left", note: "The rule now looks up the old value of the match column as well as the new one." },
      { code: orders3, repair: "On delete, refresh every total", note: "The deleted row can no longer be read, so this version recalculates the whole column." },
      { code: orders4, repair: "On delete, use the row's last values", note: "The change still carries the values of the deleted row, so the rule can find the one total." },
    ],
    rows: {
      Customers: { 1: { name: "Ada", region: "North", discount: 0 }, 2: { name: "Birch", region: "South", discount: 10 } },
      Orders: { 1: { customer: 1, qty: 2, price: 10 }, 2: { customer: 1, qty: 1, price: 50 }, 3: { customer: 2, qty: 4, price: 5 } },
      Rates: { 1: { region: "North", percent: 20 }, 2: { region: "South", percent: 10 } },
    },
    tests: [
      { name: "a new quantity changes the amount", edits: [set("Orders", 1, "qty", 3)], cell: ["Orders", 1, "amount"], value: 30 },
      { name: "a new price changes the customer's total", edits: [set("Orders", 2, "price", 40)], cell: ["Customers", 1, "spent"], value: 60 },
      { name: "a new discount changes the customer's orders", edits: [set("Customers", 2, "discount", 50)], cell: ["Orders", 3, "amount"], value: 10 },
      { name: "a new discount changes the total too", edits: [set("Customers", 2, "discount", 50)], cell: ["Customers", 2, "spent"], value: 10 },
      { name: "a moved order counts for its new customer", edits: [set("Orders", 1, "customer", 2)], cell: ["Customers", 2, "spent"], value: 36 },
      { name: "an added order counts", edits: [[{ do: "add", table: "Orders", row: 4, values: { customer: 2, qty: 1, price: 100 } }]], cell: ["Customers", 2, "spent"], value: 108 },
      { name: "a new tax rate changes the tax", edits: [set("Rates", 1, "percent", 30)], cell: ["Customers", 1, "tax"], value: 21 },
      { name: "a new region picks another rate", edits: [set("Customers", 1, "region", "South")], cell: ["Customers", 1, "tax"], value: 7 },
      { name: "a cleared price empties the amount", edits: [set("Orders", 3, "price", null)], cell: ["Orders", 3, "amount"], value: 0 },
    ],
  },
  {
    id: "stock",
    title: "Stock moves",
    schema: `Items
  name   text
  cost   number
  value  = SUM(Moves.value WHERE item = $id)

Moves
  item   -> Items
  qty    number
  value  = $qty * $item.cost
`,
    versions: [
      { code: stock1, repair: "", note: "" },
      { code: stock2, repair: "Put the table in the name", note: "Two tables both have a column named value. The list of cells already seen now tells them apart." },
    ],
    rows: {
      Items: { 1: { name: "Bolt", cost: 2 }, 2: { name: "Hinge", cost: 5 } },
      Moves: { 1: { item: 1, qty: 10 }, 2: { item: 2, qty: 4 }, 3: { item: 1, qty: 5 } },
    },
    tests: [
      { name: "a new cost changes the stock value", edits: [set("Items", 1, "cost", 3)], cell: ["Items", 1, "value"], value: 45 },
      { name: "a new quantity changes the stock value", edits: [set("Moves", 2, "qty", 6)], cell: ["Items", 2, "value"], value: 30 },
      { name: "a moved row leaves the old item", edits: [set("Moves", 3, "item", 2)], cell: ["Items", 1, "value"], value: 20 },
      { name: "a moved row reaches the new item", edits: [set("Moves", 3, "item", 2)], cell: ["Items", 2, "value"], value: 45 },
      { name: "a deleted row no longer counts", edits: [[{ do: "remove", table: "Moves", row: 3 }]], cell: ["Items", 1, "value"], value: 20 },
      { name: "each item has its own cost", edits: [set("Items", 2, "cost", 6)], cell: ["Items", 2, "value"], value: 24 },
    ],
  },
];

export type TestResult = { name: string; passed: boolean };

/** The tests that came with the patch, run on the rule as it stands now. */
export function runOwnTests(sample: Sample, rule: Rule): TestResult[] {
  const schema = parseSchema(sample.schema);
  return sample.tests.map(({ name, edits, cell: [table, row, column], value }) => {
    const sheet = new Sheet(schema, sample.rows);
    try {
      for (const e of edits) sheet.apply(e, rule);
    } catch {
      return { name, passed: false };
    }
    const shown = sheet.value(table, row, column);
    return { name, passed: shown === value || (typeof shown === "number" && typeof value === "number" && Math.abs(shown - value) < 1e-9) };
  });
}
