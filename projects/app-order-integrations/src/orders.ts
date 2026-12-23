import type pg from "pg";
import { tx, type Service } from "./db.js";
import type { Send } from "./outside.js";

export interface NewOrder {
  buyer: string;
  email: string;
  cents: number;
}

export class Conflict extends Error {}

const FIRST: [Service, string] = ["payments", "charge"];
const AFTER_PAYMENT: [Service, string][] = [["email", "ticket_email"], ["push", "ticket_push"]];

export async function enqueue(c: pg.PoolClient, orderId: number, items: [Service, string][]) {
  for (const [service, action] of items) {
    await c.query("insert into deliveries (order_id, service, action) values ($1,$2,$3) on conflict (order_id, action) do nothing",
      [orderId, service, action]);
  }
}

export const followUps = (c: pg.PoolClient, orderId: number) => enqueue(c, orderId, AFTER_PAYMENT);

/** The order and its first delivery commit together, so neither can exist without the other. */
export async function placeOrder(pool: pg.Pool, order: NewOrder, requestKey?: string): Promise<{ id: number; repeated: boolean }> {
  return tx(pool, async (c) => {
    const made = await c.query(
      "insert into orders (request_key, buyer, email, cents) values ($1,$2,$3,$4) on conflict (request_key) do nothing returning id",
      [requestKey ?? null, order.buyer, order.email, order.cents]);
    if (made.rowCount) {
      await enqueue(c, made.rows[0].id, [FIRST]);
      return { id: made.rows[0].id as number, repeated: false };
    }
    const old = (await c.query("select id, buyer, email, cents from orders where request_key = $1", [requestKey])).rows[0];
    if (old.buyer !== order.buyer || old.cents !== order.cents) throw new Conflict("that Idempotency-Key was used for a different order");
    return { id: old.id as number, repeated: true };
  });
}

/** What the app did before: call every vendor inside the request, and let the phone retry once when it fails. */
export async function placeOrderInline(pool: pg.Pool, order: NewOrder, send: Send): Promise<{ id: number; failed?: string }> {
  const id: number = (await pool.query("insert into orders (buyer, email, cents) values ($1,$2,$3) returning id",
    [order.buyer, order.email, order.cents])).rows[0].id;
  let failed: string | undefined;
  for (let attempt = 1; attempt <= 2; attempt++) {
    failed = undefined;
    try {
      for (const [service, action] of [FIRST, ...AFTER_PAYMENT]) {
        await send({ service, action, orderId: id, email: order.email }).catch((e: Error) => {
          throw new Error(`${service}: ${e.message}`);
        });
      }
      break;
    } catch (e) {
      failed = (e as Error).message;
    }
  }
  if (failed) await pool.query("update orders set status = 'failed' where id = $1", [id]);
  return { id, failed };
}

export async function cancelOrder(pool: pg.Pool, id: number): Promise<"refunding" | "not_charged"> {
  return tx(pool, async (c) => {
    const order = (await c.query("select status from orders where id = $1 for update", [id])).rows[0];
    if (!order) throw new Conflict("no such order");
    if (order.status === "failed") throw new Conflict("that checkout failed, so there is no order to cancel");
    await c.query("update orders set status = 'cancelled' where id = $1", [id]);
    const charge = (await c.query("select state, attempts from deliveries where order_id = $1 and action = 'charge' for update", [id])).rows[0];
    // A charge that was attempted may have gone through, so it keeps going and the worker refunds it once it lands.
    const inDoubt = charge?.state === "sending" || (charge?.state === "waiting" && charge.attempts > 0);
    await c.query(
      `update deliveries set state = 'skipped' where order_id = $1 and action <> 'refund' and state in ('waiting','needs_fix')
       and not (action = 'charge' and $2)`, [id, inDoubt]);
    if (charge?.state === "done") await enqueue(c, id, [["payments", "refund"]]);
    return charge?.state === "done" || inDoubt ? "refunding" : "not_charged";
  });
}

export async function fixEmail(pool: pg.Pool, id: number, email: string) {
  await tx(pool, async (c) => {
    const found = await c.query("update orders set email = $2 where id = $1", [id, email]);
    if (!found.rowCount) throw new Conflict("no such order");
    await c.query("update deliveries set state = 'waiting', next_at = clock_timestamp(), last_error = null where order_id = $1 and state = 'needs_fix'", [id]);
  });
}
