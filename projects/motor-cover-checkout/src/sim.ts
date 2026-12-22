import { randomBytes } from 'node:crypto';
import type { Pool } from 'pg';
import { sign } from './domain';

export interface Delivery {
  body: string;
  signature: string;
}

/** Stand-in payment gateway: it charges an order once, then reports by signed webhook. */
export async function charge(pool: Pool, secret: string, orderId: string, amountCents: number): Promise<Delivery> {
  await pool.query('INSERT INTO sim_charges (order_id, charge_id, amount_cents) VALUES ($1, $2, $3) ON CONFLICT (order_id) DO NOTHING', [
    orderId,
    `ch_${randomBytes(6).toString('hex')}`,
    amountCents,
  ]);
  const { rows } = await pool.query('SELECT charge_id, amount_cents FROM sim_charges WHERE order_id = $1', [orderId]);
  const body = JSON.stringify({ eventId: `evt_${rows[0].charge_id}`, orderId, amountCents: rows[0].amount_cents });
  return { body, signature: sign(body, secret) };
}

export async function refund(pool: Pool, orderId: string): Promise<void> {
  await pool.query('UPDATE sim_charges SET refunded = true WHERE order_id = $1', [orderId]);
}

export async function cancelPolicy(pool: Pool, orderId: string): Promise<void> {
  await pool.query('DELETE FROM sim_policies WHERE order_id = $1', [orderId]);
}

export class InsurerUnavailable extends Error {}

/** Stand-in insurer: issuing is idempotent on the order id, as we would require of a real one. */
export async function issuePolicy(pool: Pool, orderId: string, insurer: string): Promise<string> {
  const fault = (await pool.query('SELECT fault FROM sim_faults WHERE order_id = $1', [orderId])).rows[0]?.fault;
  if (fault === 'insurer_down') throw new InsurerUnavailable(`${insurer} returned 503. Nothing was issued.`);
  const prefix = insurer.slice(0, 2).toUpperCase();
  await pool.query('INSERT INTO sim_policies (order_id, policy_no, insurer) VALUES ($1, $2, $3) ON CONFLICT (order_id) DO NOTHING', [
    orderId,
    `${prefix}-${randomBytes(4).toString('hex').toUpperCase()}`,
    insurer,
  ]);
  if (fault === 'insurer_timeout') {
    await pool.query('DELETE FROM sim_faults WHERE order_id = $1', [orderId]);
    throw new InsurerUnavailable(`${insurer} timed out. We do not know whether a policy was issued.`);
  }
  return (await pool.query('SELECT policy_no FROM sim_policies WHERE order_id = $1', [orderId])).rows[0].policy_no;
}
