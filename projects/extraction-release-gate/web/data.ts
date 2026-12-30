export type Field = "revenue" | "cogs" | "grossMargin" | "ebitda" | "netDebt";
export const FIELDS: Field[] = ["revenue", "cogs", "grossMargin", "ebitda", "netDebt"];
export const LABELS: Record<Field, string> = {
  revenue: "Revenue", cogs: "Cost of goods", grossMargin: "Gross margin", ebitda: "EBITDA (reported)", netDebt: "Net debt",
};
export interface Answer { value: number | null; quote: string }
export type Run = Record<string, Partial<Record<Field, Answer>>>;
export interface Doc { id: string; name: string; text: string; truth: Record<Field, number> }

// Every company, figure and model answer here is made up.
export const DOCS: Doc[] = [
  { id: "d1", name: "Harbor Valve Co · September", text: `Harbor Valve Co, monthly report, September 2026
Revenue was $4,200,000 (prior year: $3,900,000).
Cost of goods sold was $2,520,000.
Gross margin was $1,680,000.
EBITDA was $610,000. Adjusted EBITDA, after one-off items, was $745,000.
Net debt at month end was $5,100,000.`,
    truth: { revenue: 4200000, cogs: 2520000, grossMargin: 1680000, ebitda: 610000, netDebt: 5100000 } },
  { id: "d2", name: "Northfield Dental Group · September", text: `Northfield Dental Group, September 2026 (all amounts in thousands)
Total revenue: $2,310
Cost of services: $1,155
Gross margin: $1,155
EBITDA: $402
Net debt: $1,870`,
    truth: { revenue: 2310000, cogs: 1155000, grossMargin: 1155000, ebitda: 402000, netDebt: 1870000 } },
  { id: "d3", name: "Cedar Route Logistics · September", text: `Cedar Route Logistics, September 2026
Budget revenue for the month was $7.5 million.
Actual revenue was $6.8 million.
Cost of goods was $4.9 million.
Gross margin was $1.9 million.
EBITDA was $0.8 million.
Net debt stood at $12.4 million.`,
    truth: { revenue: 6800000, cogs: 4900000, grossMargin: 1900000, ebitda: 800000, netDebt: 12400000 } },
  { id: "d4", name: "Pinecrest Software · September", text: `Pinecrest Software, September 2026
Revenue: $980,000
Cost of revenue: $215,000
Gross margin: $765,000
EBITDA: $190,000
Debt of $1,400,000 less cash of $550,000 gives net debt of $850,000.`,
    truth: { revenue: 980000, cogs: 215000, grossMargin: 765000, ebitda: 190000, netDebt: 850000 } },
];

const a = (value: number | null, quote: string): Answer => ({ value, quote });
const right: Run = {
  d1: {
    revenue: a(4200000, "Revenue was $4,200,000"), cogs: a(2520000, "Cost of goods sold was $2,520,000."),
    grossMargin: a(1680000, "Gross margin was $1,680,000."), ebitda: a(610000, "EBITDA was $610,000."),
    netDebt: a(5100000, "Net debt at month end was $5,100,000."),
  },
  d2: {
    revenue: a(2310000, "Total revenue: $2,310"), cogs: a(1155000, "Cost of services: $1,155"),
    grossMargin: a(1155000, "Gross margin: $1,155"), ebitda: a(402000, "EBITDA: $402"), netDebt: a(1870000, "Net debt: $1,870"),
  },
  d3: {
    revenue: a(6800000, "Actual revenue was $6.8 million."), cogs: a(4900000, "Cost of goods was $4.9 million."),
    grossMargin: a(1900000, "Gross margin was $1.9 million."), ebitda: a(800000, "EBITDA was $0.8 million."),
    netDebt: a(12400000, "Net debt stood at $12.4 million."),
  },
  d4: {
    revenue: a(980000, "Revenue: $980,000"), cogs: a(215000, "Cost of revenue: $215,000"),
    grossMargin: a(765000, "Gross margin: $765,000"), ebitda: a(190000, "EBITDA: $190,000"),
    netDebt: a(850000, "net debt of $850,000"),
  },
};
const change = (edits: Run): Run =>
  Object.fromEntries(Object.entries(right).map(([id, fields]) => [id, { ...fields, ...edits[id] }]));

export const RUNS: Record<"current" | "candidate", Run> = {
  current: change({
    d2: { revenue: a(2310, "Total revenue: $2,310"), netDebt: a(1870, "Net debt: $1,870") },
    d3: { revenue: a(7500000, "Budget revenue for the month was $7.5 million.") },
    d4: { netDebt: a(1400000, "Debt of $1,400,000") },
  }),
  candidate: change({
    d1: { ebitda: a(745000, "Adjusted EBITDA, after one-off items, was $745,000.") },
    d4: { netDebt: a(850000, "Net debt was $850,000.") },
  }),
};
