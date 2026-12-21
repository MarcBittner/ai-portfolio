import type { SourceId } from "./schemas";

export type TableSpec = {
  table: string;
  layer: "bronze" | "silver" | "gold";
  owner: SourceId | "cross-source";
  adr?: string;
  keyCols: string[];
  cols: string[];
};

export const TABLES: TableSpec[] = [
  { table: "bronze_crm", layer: "bronze", owner: "crm", keyCols: ["batch_id", "row_hash"], cols: ["batch_id", "row_hash", "payload", "updated_at"] },
  { table: "bronze_ads", layer: "bronze", owner: "ads", keyCols: ["batch_id", "row_hash"], cols: ["batch_id", "row_hash", "payload", "updated_at"] },
  { table: "bronze_timesheets", layer: "bronze", owner: "timesheets", keyCols: ["batch_id", "row_hash"], cols: ["batch_id", "row_hash", "payload", "updated_at"] },
  { table: "silver_deals", layer: "silver", owner: "crm", keyCols: ["deal_id"], cols: ["deal_id", "client", "amount_usd", "stage", "updated_at"] },
  { table: "silver_spend", layer: "silver", owner: "ads", keyCols: ["campaign_id"], cols: ["campaign_id", "client", "day", "spend_usd", "updated_at"] },
  { table: "silver_hours", layer: "silver", owner: "timesheets", keyCols: ["entry_id"], cols: ["entry_id", "client", "day", "hours", "updated_at"] },
  { table: "gold_client_month", layer: "gold", owner: "cross-source", adr: "ADR-003", keyCols: ["client_month"], cols: ["client_month", "client", "month", "won_usd", "open_usd", "spend_usd", "hours", "updated_at"] },
];

export const ADRS = [
  { id: "ADR-001", title: "One owning source per table", decision: "Every bronze and silver table has exactly one owning source system. A second writer is rejected at registration time." },
  { id: "ADR-002", title: "Idempotent MERGE loads", decision: "Silver and gold are loaded with MERGE on the natural key, newest updated_at wins, so replaying any export changes nothing." },
  { id: "ADR-003", title: "Gold may join sources", decision: "gold_client_month is the one cross-source table. It joins crm, ads and timesheets on the normalized client name and is rebuilt only from silver." },
];

export function validateOwnership(specs: TableSpec[]): string[] {
  const errors: string[] = [];
  const adrIds = new Set(ADRS.map((a) => a.id));
  const names = new Set<string>();
  for (const t of specs) {
    if (names.has(t.table)) errors.push(`${t.table}: registered twice`);
    names.add(t.table);
    if (t.owner === "cross-source" && (!t.adr || !adrIds.has(t.adr))) errors.push(`${t.table}: cross-source table needs a documented decision`);
    if (t.owner !== "cross-source" && t.layer === "gold") errors.push(`${t.table}: gold must be cross-source`);
  }
  return errors;
}
