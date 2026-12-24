import { createHash } from "node:crypto";
import { EventEmitter } from "node:events";
import { readFileSync } from "node:fs";
import pg from "pg";

export const changes = new EventEmitter().setMaxListeners(0);

export const pool = new pg.Pool({
  connectionString: process.env.DATABASE_URL ?? "postgresql://postgres@127.0.0.1:5432/postgres",
  max: 6,
});

export const rows = async <T = any>(sql: string, args: unknown[] = []): Promise<T[]> =>
  (await pool.query(sql, args)).rows as T[];

export async function migrate(): Promise<void> {
  await pool.query(readFileSync(new URL("./schema.sql", import.meta.url), "utf8"));
}

export async function log(orderId: string, text: string): Promise<void> {
  await pool.query("INSERT INTO events (order_id, text) VALUES ($1, $2)", [orderId, text]);
  changes.emit("change");
}

export async function cachePayload(orderId: string, vendor: string, body: string): Promise<{ id: string; sha256: string }> {
  const sha256 = createHash("sha256").update(body).digest("hex");
  const [row] = await rows<{ id: string }>(
    `WITH ins AS (
       INSERT INTO vendor_payloads (order_id, vendor, sha256, body) VALUES ($1, $2, $3, $4)
       ON CONFLICT (order_id, vendor, sha256) DO NOTHING RETURNING id)
     SELECT id FROM ins
     UNION ALL SELECT id FROM vendor_payloads WHERE order_id = $1 AND vendor = $2 AND sha256 = $3
     LIMIT 1`,
    [orderId, vendor, sha256, body],
  );
  return { id: row!.id, sha256 };
}

const COUNTIES = ["Cuyahoga", "Maricopa", "Wake", "Travis", "Duval", "Franklin"];
const CREDITORS = ["Northfield Credit Union", "Harbor Supply Co", "Oakline Builders", "State Revenue Office"];

/** Closed files from earlier years, so the containment search has something for the GIN index to narrow. */
async function seedArchive(): Promise<void> {
  await pool.query(
    `INSERT INTO records (file_no, county, vendor, doc)
     SELECT 'ARC-' || (10000 + n), ($1::text[])[1 + n % 6], 'courts',
       jsonb_build_object('name', 'Archived party ' || n, 'liens',
         CASE WHEN n % 40 = 0 THEN jsonb_build_array(jsonb_build_object(
           'type', (ARRAY['judgment','mechanics','federal_tax'])[1 + n / 40 % 3],
           'docket', 'CV-' || n, 'creditor', ($2::text[])[1 + n / 40 % 4],
           'amountCents', 100000 + n * 37, 'filed', '2021-03-15'))
         ELSE '[]'::jsonb END)
     FROM generate_series(1, 6000) n`,
    [COUNTIES, CREDITORS],
  );
  await pool.query("ANALYZE records");
}

export async function resetData(): Promise<void> {
  await pool.query("TRUNCATE orders, records, vendor_payloads, correlations, events, notifications, invoices RESTART IDENTITY");
  await seedArchive();
  changes.emit("change");
}
