import { PoolClient } from "pg";

export async function post(c: PoolClient, orderId: number | null, kind: string, postings: [string, number][]): Promise<void> {
  const lines = postings.filter(([, cents]) => cents !== 0);
  if (!lines.length) return;
  const txn = await c.query("INSERT INTO ledger_txns (order_id, kind) VALUES ($1,$2) RETURNING id", [orderId, kind]);
  for (const [account, cents] of lines) {
    await c.query("INSERT INTO ledger_postings (txn_id, account_id, amount_cents) VALUES ($1,$2,$3)", [txn.rows[0].id, account, cents]);
  }
}

export async function balance(c: PoolClient, account: string): Promise<number> {
  const r = await c.query("SELECT balance_cents FROM accounts WHERE id = $1 FOR UPDATE", [account]);
  return r.rows[0].balance_cents;
}
