/** The bank and the vendor: other companies, each with its own commit. A reply can be lost after they have acted. */
import { pool } from "./db";

export async function bankPay(ws: string, key: string, payee: string, amount: number): Promise<{ payment: number; repeated: boolean }> {
  const { rows } = await pool().query(
    `WITH made AS (
       INSERT INTO bank.payments (ws, key, payee, amount) VALUES ($1, $2, $3, $4) ON CONFLICT (ws, key) DO NOTHING RETURNING id)
     SELECT id, false AS repeated FROM made`, [ws, key, payee, amount]);
  const row = rows[0] ?? (await pool().query("SELECT id, true AS repeated FROM bank.payments WHERE ws = $1 AND key = $2", [ws, key])).rows[0];
  await pool().query("INSERT INTO bank.requests (ws, key, payment_id, repeated) VALUES ($1, $2, $3, $4)", [ws, key, row.id, row.repeated]);
  return { payment: row.id, repeated: row.repeated };
}

export async function bankKnows(ws: string, key: string): Promise<number | null> {
  const { rows } = await pool().query("SELECT id FROM bank.payments WHERE ws = $1 AND key = $2", [ws, key]);
  return rows[0]?.id ?? null;
}

/** Asks the vendor to cancel. Asking twice gives the same answer. */
export async function vendorCancel(ws: string, item: number): Promise<"cancelled" | "shipped"> {
  await pool().query("UPDATE vendor.orders SET state = 'cancelled' WHERE ws = $1 AND item_id = $2 AND state = 'packing'", [ws, item]);
  const { rows } = await pool().query("SELECT state FROM vendor.orders WHERE ws = $1 AND item_id = $2", [ws, item]);
  return rows[0]?.state === "shipped" ? "shipped" : "cancelled";
}
