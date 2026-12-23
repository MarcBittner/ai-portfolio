import pg from "pg";
import { seed } from "./seed.js";

pg.types.setTypeParser(1082, (v) => v);
pg.types.setTypeParser(1700, Number);

export type Role = "intake" | "analyst" | "agent";
export type Ctx = { client: string; role: Role };

export const pool = new pg.Pool({ connectionString: process.env.DATABASE_URL, max: 8 });

const TENANT_TABLES = ["funds", "investors", "contracts", "deliveries", "cashflows", "quarantine", "field_usage", "audit_log"];

const SCHEMA = `
CREATE TABLE funds (id text PRIMARY KEY, client_id text NOT NULL, name text NOT NULL, nav_usd numeric NOT NULL);
CREATE TABLE investors (ref text PRIMARY KEY, client_id text NOT NULL, name text, erased_at timestamptz);
CREATE TABLE fx_rates (on_date date, currency text, usd numeric NOT NULL, PRIMARY KEY (on_date, currency));
CREATE TABLE contracts (client_id text, version int, mapping jsonb NOT NULL, PRIMARY KEY (client_id, version));
CREATE TABLE deliveries (id serial PRIMARY KEY, client_id text NOT NULL, file_name text NOT NULL, body text NOT NULL,
  status text NOT NULL, contract_version int NOT NULL, added int NOT NULL DEFAULT 0, unchanged int NOT NULL DEFAULT 0,
  revised int NOT NULL DEFAULT 0, held int NOT NULL DEFAULT 0, note text NOT NULL DEFAULT '', at timestamptz NOT NULL DEFAULT now());
CREATE TABLE cashflows (client_id text NOT NULL, txn_id text NOT NULL, fund_id text NOT NULL REFERENCES funds, investor_ref text NOT NULL REFERENCES investors,
  on_date date NOT NULL, kind text NOT NULL CHECK (kind IN ('call','distribution')), currency text NOT NULL,
  amount numeric NOT NULL CHECK (amount > 0), amount_usd numeric NOT NULL, revision int NOT NULL DEFAULT 1, delivery_id int NOT NULL,
  PRIMARY KEY (client_id, txn_id));
CREATE TABLE quarantine (client_id text NOT NULL, txn_id text NOT NULL, delivery_id int NOT NULL, raw jsonb NOT NULL, reason text NOT NULL,
  PRIMARY KEY (client_id, txn_id));
CREATE TABLE field_usage (client_id text, field text, deprecated boolean NOT NULL, calls int NOT NULL DEFAULT 0, PRIMARY KEY (client_id, field));
CREATE TABLE audit_log (id serial PRIMARY KEY, client_id text NOT NULL, actor text NOT NULL, action text NOT NULL, rows int NOT NULL, at timestamptz NOT NULL DEFAULT now());
`;

const GRANTS = `
GRANT USAGE ON SCHEMA public TO intake, analyst, agent;
GRANT SELECT ON funds, fx_rates TO intake, analyst, agent;
GRANT SELECT ON cashflows TO intake, analyst, agent;
GRANT SELECT ON contracts, deliveries, quarantine, field_usage, audit_log TO intake, analyst;
GRANT SELECT ON investors TO intake, analyst;
GRANT SELECT (ref, client_id, erased_at) ON investors TO agent;
GRANT UPDATE (name, erased_at) ON investors TO analyst;
GRANT INSERT, UPDATE, DELETE ON deliveries, cashflows, quarantine, contracts TO intake;
GRANT INSERT ON fx_rates TO intake;
GRANT INSERT, UPDATE ON field_usage TO analyst;
GRANT INSERT ON audit_log TO intake, analyst, agent;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO intake, analyst, agent;
`;

export async function reset(): Promise<void> {
  const c = await pool.connect();
  try {
    await c.query("BEGIN");
    await c.query("DROP SCHEMA IF EXISTS public CASCADE; CREATE SCHEMA public");
    for (const r of ["intake", "analyst", "agent"]) {
      await c.query(`DO $$ BEGIN CREATE ROLE ${r} NOLOGIN; EXCEPTION WHEN duplicate_object THEN NULL; END $$`);
      await c.query(`GRANT ${r} TO CURRENT_USER`);
    }
    await c.query(SCHEMA);
    await seed(c);
    await c.query(GRANTS);
    for (const t of TENANT_TABLES) {
      await c.query(`ALTER TABLE ${t} ENABLE ROW LEVEL SECURITY`);
      await c.query(`CREATE POLICY one_client ON ${t} USING (client_id = current_setting('app.client', true)) WITH CHECK (client_id = current_setting('app.client', true))`);
    }
    await c.query("COMMIT");
  } catch (e) {
    await c.query("ROLLBACK");
    throw e;
  } finally {
    c.release();
  }
}

/** Every request query runs here: one transaction, as a limited role, pinned to one client. */
export async function scoped<T>(ctx: Ctx, fn: (c: pg.PoolClient) => Promise<T>): Promise<T> {
  const c = await pool.connect();
  try {
    await c.query("BEGIN");
    await c.query(`SET LOCAL ROLE ${ctx.role === "intake" ? "intake" : ctx.role === "agent" ? "agent" : "analyst"}`);
    await c.query("SELECT set_config('app.client', $1, true)", [ctx.client]);
    const out = await fn(c);
    await c.query("COMMIT");
    return out;
  } catch (e) {
    await c.query("ROLLBACK");
    throw e;
  } finally {
    c.release();
  }
}

export const audit = (c: pg.PoolClient, ctx: Ctx, action: string, rows: number) =>
  c.query("INSERT INTO audit_log (client_id, actor, action, rows) VALUES ($1,$2,$3,$4)", [ctx.client, ctx.role, action, rows]);
