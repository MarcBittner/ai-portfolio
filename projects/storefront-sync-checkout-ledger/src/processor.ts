import { pool } from "./db";

export type Network = "ok" | "lost_reply" | "declined";

export class NoReply extends Error {}

export async function charge(key: string, cents: number, network: Network): Promise<"charged" | "declined"> {
  if (network === "declined") return "declined";
  await pool.query("INSERT INTO processor_charges VALUES ($1,$2) ON CONFLICT DO NOTHING", [key, cents]);
  if (network === "lost_reply") throw new NoReply("no reply from the payment provider");
  return "charged";
}

export async function refundCharge(key: string, chargeKey: string, cents: number): Promise<void> {
  await pool.query("INSERT INTO processor_refunds VALUES ($1,$2,$3) ON CONFLICT DO NOTHING", [key, chargeKey, cents]);
}

export async function findCharge(key: string): Promise<boolean> {
  const r = await pool.query("SELECT 1 FROM processor_charges WHERE idempotency_key = $1", [key]);
  return !!r.rowCount;
}
