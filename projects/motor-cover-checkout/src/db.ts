import { Pool, type PoolClient } from 'pg';

const SCHEMA = `
CREATE TABLE IF NOT EXISTS orders (
  id text PRIMARY KEY,
  seq bigserial,
  buyer text NOT NULL,
  plate text NOT NULL,
  id_hash text,
  id_last4 text,
  insurer text NOT NULL,
  kind text NOT NULL,
  premium_cents integer NOT NULL CHECK (premium_cents > 0),
  status text NOT NULL,
  policy_no text,
  issue_attempts integer NOT NULL DEFAULT 0,
  issuing_until timestamptz,
  CHECK ((status = 'COVERED') = (policy_no IS NOT NULL))
);
CREATE TABLE IF NOT EXISTS order_events (
  seq bigserial PRIMARY KEY,
  order_id text NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
  at timestamptz NOT NULL DEFAULT clock_timestamp(),
  actor text NOT NULL,
  message text NOT NULL,
  request_id text NOT NULL
);
CREATE TABLE IF NOT EXISTS webhooks_seen (event_id text PRIMARY KEY, order_id text NOT NULL);
-- The sim_ tables stand for the payment gateway's and the insurers' own records.
CREATE TABLE IF NOT EXISTS sim_charges (order_id text PRIMARY KEY, charge_id text NOT NULL, amount_cents integer NOT NULL, refunded boolean NOT NULL DEFAULT false);
CREATE TABLE IF NOT EXISTS sim_policies (order_id text PRIMARY KEY, policy_no text NOT NULL UNIQUE, insurer text NOT NULL);
CREATE TABLE IF NOT EXISTS sim_faults (order_id text PRIMARY KEY, fault text NOT NULL);
`;

export async function connect(url: string): Promise<Pool> {
  const pool = new Pool({ connectionString: url, max: 10 });
  pool.on('error', (e) => console.error(JSON.stringify({ level: 'error', msg: e.message })));
  await pool.query(SCHEMA);
  return pool;
}

export async function tx<T>(pool: Pool, work: (c: PoolClient) => Promise<T>): Promise<T> {
  const c = await pool.connect();
  try {
    await c.query('BEGIN');
    const out = await work(c);
    await c.query('COMMIT');
    return out;
  } catch (e) {
    await c.query('ROLLBACK');
    throw e;
  } finally {
    c.release();
  }
}
