import type { DatabaseSync } from "node:sqlite";
import { CUSTOMERS, DAYS, LAST_DAY, rebuildModels, sourceOrders } from "./warehouse.js";

export type Role = "viewer" | "operator" | "admin";
export type ActionName = "pause_sync" | "reload_batch" | "apply_column_mapping" | "resume_sync" | "activate_pipeline";

export const ACTIONS: Record<ActionName, { label: string; risk: "low" | "high"; approver: Role; touches: string }> = {
  pause_sync: { label: "Pause the reverse ETL sync to the CRM", risk: "low", approver: "operator", touches: "scheduler state" },
  reload_batch: { label: "Re-read last night's batch from the source and replace it", risk: "high", approver: "admin", touches: "customer data in the warehouse" },
  apply_column_mapping: { label: "Map the renamed source column and backfill last night", risk: "high", approver: "admin", touches: "pipeline definition and customer data" },
  resume_sync: { label: "Resume the reverse ETL sync and write to the CRM", risk: "high", approver: "admin", touches: "the customer's CRM" },
  activate_pipeline: { label: "Create the drafted table and schedule it", risk: "low", approver: "operator", touches: "warehouse schema" },
};

const RANK: Record<Role, number> = { viewer: 0, operator: 1, admin: 2 };
export const mayApprove = (role: Role, action: ActionName) => RANK[role] >= RANK[ACTIONS[action].approver];

function replaceOrders(db: DatabaseSync) {
  db.prepare("DELETE FROM raw_orders WHERE day = ?").run(LAST_DAY);
  const rows = sourceOrders(DAYS - 1);
  const ins = db.prepare("INSERT INTO raw_orders VALUES (?,?,?,?,?)");
  for (const o of rows) ins.run(o.id, o.customer_id, o.day, o.amount_cents, o.status);
  return rows.length;
}

const record = (db: DatabaseSync, target: string, rows: number, cols: string) =>
  db.prepare("INSERT INTO load_runs (target, day, row_count, source_columns, null_rate, status) VALUES (?,?,?,?,0,'success')").run(target, LAST_DAY, rows, cols);

/** Idempotent upsert: a second run with unchanged data writes nothing. */
export function reverseEtl(db: DatabaseSync): number {
  const paused = (db.prepare("SELECT paused FROM sync_state WHERE name = 'crm_health_sync'").get() as { paused: number }).paused;
  if (paused) return 0;
  return Number(
    db
      .prepare(
        `INSERT INTO crm_contacts (customer_id, email, lifetime_value) SELECT id, email, lifetime_value FROM dim_customers WHERE email IS NOT NULL
         ON CONFLICT(customer_id) DO UPDATE SET email = excluded.email, lifetime_value = excluded.lifetime_value
         WHERE crm_contacts.email IS NOT excluded.email OR crm_contacts.lifetime_value IS NOT excluded.lifetime_value`,
      )
      .run().changes,
  );
}

export function execute(db: DatabaseSync, action: ActionName, table: string, draftSql?: string): string {
  switch (action) {
    case "pause_sync":
      db.exec("UPDATE sync_state SET paused = 1");
      return "crm_health_sync paused; nothing else is written to the CRM";
    case "resume_sync":
      db.exec("UPDATE sync_state SET paused = 0");
      return `sync resumed, ${reverseEtl(db)} CRM records updated`;
    case "reload_batch": {
      if (table === "raw_customers") {
        db.exec("UPDATE raw_customers SET email = 'user' || id || '@example.com' WHERE email IS NULL");
        record(db, table, CUSTOMERS, "id,full_name,email,plan,created_day");
        rebuildModels(db);
        return "customer batch re-read; blank emails filled from the source; models rebuilt";
      }
      const n = replaceOrders(db);
      record(db, "raw_orders", n, "id,customer_id,day,amount_cents,status");
      rebuildModels(db);
      return `${n} orders reloaded and downstream models rebuilt`;
    }
    case "apply_column_mapping": {
      const n = replaceOrders(db);
      record(db, "raw_orders", n, "id,customer_id,day,amount_cents,status");
      rebuildModels(db);
      return `amount_minor mapped to amount_cents; ${n} orders backfilled and models rebuilt`;
    }
    case "activate_pipeline": {
      if (!draftSql) throw new Error("no draft to activate");
      db.exec(`DROP TABLE IF EXISTS agent_pipeline; CREATE TABLE agent_pipeline AS ${draftSql}`);
      const n = (db.prepare("SELECT COUNT(*) AS n FROM agent_pipeline").get() as { n: number }).n;
      return `agent_pipeline created with ${n} rows, scheduled nightly (simulated scheduler)`;
    }
  }
}
