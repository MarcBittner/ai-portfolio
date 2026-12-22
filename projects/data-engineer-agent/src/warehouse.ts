import { DatabaseSync } from "node:sqlite";

export type Scenario = "volume_drop" | "schema_drift" | "null_spike" | "healthy";

export const SCENARIOS: Record<Scenario, { title: string; alert: string }> = {
  volume_drop: { title: "Orders load shrank overnight", alert: "Last night's orders load finished green, but the revenue dashboard looks wrong." },
  schema_drift: { title: "Source renamed a column", alert: "The billing source shipped a release. The nightly sync still says success." },
  null_spike: { title: "Customer emails went blank", alert: "Sales says new accounts in the CRM have no email address." },
  healthy: { title: "Nothing is wrong", alert: "Someone asks whether last night's data is safe to use." },
};

export type Edge = { from: string; to: string };
export type Asset = { name: string; kind: "source" | "table" | "dashboard" | "reverse_etl" | "ml_model"; owner: string; description: string };

export const ASSETS: Asset[] = [
  { name: "billing_db", kind: "source", owner: "platform", description: "Postgres billing database (simulated)" },
  { name: "crm_app", kind: "source", owner: "sales-ops", description: "CRM application (simulated)" },
  { name: "raw_orders", kind: "table", owner: "data", description: "Orders ingested nightly from billing_db" },
  { name: "raw_customers", kind: "table", owner: "data", description: "Accounts ingested nightly from crm_app" },
  { name: "stg_orders", kind: "table", owner: "data", description: "Paid orders with amounts in dollars" },
  { name: "fct_revenue_daily", kind: "table", owner: "analytics", description: "Revenue per day and plan" },
  { name: "dim_customers", kind: "table", owner: "analytics", description: "One row per account with lifetime value" },
  { name: "exec_revenue_dashboard", kind: "dashboard", owner: "finance", description: "Board-facing revenue dashboard" },
  { name: "crm_health_sync", kind: "reverse_etl", owner: "sales-ops", description: "Writes account value and email back into the CRM" },
  { name: "churn_model_features", kind: "ml_model", owner: "ml", description: "Features for the churn score" },
];

export const EDGES: Edge[] = [
  { from: "billing_db", to: "raw_orders" },
  { from: "crm_app", to: "raw_customers" },
  { from: "raw_orders", to: "stg_orders" },
  { from: "stg_orders", to: "fct_revenue_daily" },
  { from: "stg_orders", to: "dim_customers" },
  { from: "raw_customers", to: "dim_customers" },
  { from: "raw_customers", to: "fct_revenue_daily" },
  { from: "fct_revenue_daily", to: "exec_revenue_dashboard" },
  { from: "dim_customers", to: "crm_health_sync" },
  { from: "dim_customers", to: "churn_model_features" },
];

export const PII_COLUMNS = ["email", "full_name"];

export const MODELS: Record<string, string> = {
  stg_orders: "SELECT id, customer_id, day, amount_cents / 100.0 AS amount FROM raw_orders WHERE status = 'paid'",
  fct_revenue_daily:
    "SELECT o.day, c.plan, ROUND(SUM(o.amount), 2) AS revenue, COUNT(*) AS orders FROM stg_orders o JOIN raw_customers c ON c.id = o.customer_id GROUP BY o.day, c.plan",
  dim_customers:
    "SELECT c.id, c.full_name, c.email, c.plan, ROUND(COALESCE(SUM(o.amount), 0), 2) AS lifetime_value FROM raw_customers c LEFT JOIN stg_orders o ON o.customer_id = c.id GROUP BY c.id",
};

export const DAYS = 15;
export const day = (i: number) => `2026-03-${String(i + 1).padStart(2, "0")}`;
export const LAST_DAY = day(DAYS - 1);
const ORDERS_PER_DAY = 40;
export const CUSTOMERS = 60;

export type Order = { id: number; customer_id: number; day: string; amount_cents: number; status: string };
export const sourceOrders = (d: number): Order[] =>
  Array.from({ length: ORDERS_PER_DAY + ((d * 7) % 5) }, (_, n) => ({
    id: d * 100 + n,
    customer_id: ((d * 13 + n * 7) % CUSTOMERS) + 1,
    day: day(d),
    amount_cents: 2000 + ((d * 31 + n * 97) % 180) * 100,
    status: n % 11 === 0 ? "refunded" : "paid",
  }));

export function rebuildModels(db: DatabaseSync) {
  for (const [name, sql] of Object.entries(MODELS)) db.exec(`DROP TABLE IF EXISTS ${name}; CREATE TABLE ${name} AS ${sql}`);
}

export function createWarehouse(scenario: Scenario): DatabaseSync {
  const db = new DatabaseSync(":memory:");
  db.exec(`
    CREATE TABLE raw_orders (id INTEGER PRIMARY KEY, customer_id INTEGER, day TEXT, amount_cents INTEGER, status TEXT);
    CREATE TABLE raw_customers (id INTEGER PRIMARY KEY, full_name TEXT, email TEXT, plan TEXT, created_day TEXT);
    CREATE TABLE load_runs (id INTEGER PRIMARY KEY, target TEXT, day TEXT, row_count INTEGER, source_columns TEXT, null_rate REAL, status TEXT);
    CREATE TABLE crm_contacts (customer_id INTEGER PRIMARY KEY, email TEXT, lifetime_value REAL);
    CREATE TABLE sync_state (name TEXT PRIMARY KEY, paused INTEGER NOT NULL DEFAULT 0);
    INSERT INTO sync_state (name) VALUES ('crm_health_sync');
  `);
  const cust = db.prepare("INSERT INTO raw_customers VALUES (?,?,?,?,?)");
  for (let i = 1; i <= CUSTOMERS; i++) {
    const blank = scenario === "null_spike" && i > 40;
    cust.run(i, `Account ${i}`, blank ? null : `user${i}@example.com`, ["starter", "team", "enterprise"][i % 3]!, i > 40 ? LAST_DAY : day(0));
  }
  const ins = db.prepare("INSERT INTO raw_orders VALUES (?,?,?,?,?)");
  const run = db.prepare("INSERT INTO load_runs (target, day, row_count, source_columns, null_rate, status) VALUES (?,?,?,?,?,'success')");
  const orderCols = "id,customer_id,day,amount_cents,status";
  for (let d = 0; d < DAYS; d++) {
    let rows = sourceOrders(d);
    let cols = orderCols;
    let nullRate = 0;
    const last = d === DAYS - 1;
    if (last && scenario === "volume_drop") rows = rows.slice(0, 3);
    if (last && scenario === "schema_drift") {
      cols = "id,customer_id,day,amount_minor,status";
      nullRate = 1;
    }
    for (const o of rows) ins.run(o.id, o.customer_id, o.day, last && scenario === "schema_drift" ? null : o.amount_cents, o.status);
    run.run("raw_orders", day(d), rows.length, cols, nullRate);
    run.run("raw_customers", day(d), CUSTOMERS, "id,full_name,email,plan,created_day", last && scenario === "null_spike" ? 20 / CUSTOMERS : 0);
  }
  rebuildModels(db);
  // The CRM holds what the last good sync wrote.
  db.exec("INSERT INTO crm_contacts SELECT id, 'user' || id || '@example.com', lifetime_value FROM dim_customers");
  return db;
}
