export type Feed = "claims" | "remittances";
export type Row = Record<string, unknown>;

export interface Delivery {
  feed: Feed;
  asOf: Date;
  rows: Row[];
  declaredCount: number;
  declaredTotalCents: number;
}

type Kind = "text" | "cents" | "date" | "optionalText";

export const CONTRACTS: Record<Feed, { refreshHours: number; totalColumn: string; columns: Record<string, Kind> }> = {
  claims: {
    refreshHours: 24,
    totalColumn: "billed_cents",
    columns: {
      claim_no: "text",
      facility: "text",
      payer: "text",
      service_date: "date",
      filing_deadline: "date",
      billed_cents: "cents",
      expected_cents: "cents",
    },
  },
  remittances: {
    refreshHours: 24,
    totalColumn: "paid_cents",
    columns: { remit_no: "text", claim_no: "text", paid_cents: "cents", reason_code: "optionalText", posted_on: "date" },
  },
};

const valid: Record<Kind, (v: unknown) => boolean> = {
  text: (v) => typeof v === "string" && v.length > 0,
  cents: (v) => Number.isInteger(v) && (v as number) >= 0,
  date: (v) => typeof v === "string" && !Number.isNaN(Date.parse(v)),
  optionalText: (v) => v === null || typeof v === "string",
};

export function checkDelivery(d: Delivery, now: Date, knownClaims: ReadonlySet<string>): string[] {
  const contract = CONTRACTS[d.feed];
  const problems: string[] = [];

  const ageHours = (now.getTime() - d.asOf.getTime()) / 3_600_000;
  if (ageHours > contract.refreshHours) {
    problems.push(`Extract is ${Math.round(ageHours)} hours old. The contract allows ${contract.refreshHours}.`);
  }

  for (const [column, kind] of Object.entries(contract.columns)) {
    const bad = d.rows.filter((row) => !(column in row) || !valid[kind](row[column])).length;
    if (bad) problems.push(`Column ${column} is missing or has the wrong type in ${bad} of ${d.rows.length} rows.`);
  }

  if (d.rows.length !== d.declaredCount) {
    problems.push(`The platform declared ${d.declaredCount} rows and ${d.rows.length} arrived.`);
  }
  const total = d.rows.reduce((sum, row) => sum + (Number(row[contract.totalColumn]) || 0), 0);
  if (total !== d.declaredTotalCents) {
    problems.push(`Control total on ${contract.totalColumn} does not match: declared ${dollars(d.declaredTotalCents)}, received ${dollars(total)}.`);
  }

  const key = d.feed === "claims" ? "claim_no" : "remit_no";
  const repeated = d.rows.length - new Set(d.rows.map((row) => row[key])).size;
  if (repeated) problems.push(`${repeated} rows repeat a ${key}.`);

  if (d.feed === "remittances") {
    const orphans = d.rows.filter((row) => !knownClaims.has(String(row.claim_no))).length;
    if (orphans) problems.push(`${orphans} remittance rows name a claim this application has never received.`);
  }
  return problems;
}

export function dollars(cents: number): string {
  return (cents / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });
}
