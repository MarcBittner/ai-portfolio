import { createHash, randomUUID } from "node:crypto";
import { PoolClient } from "pg";
import { pool, tx } from "./db";
import { balance, post } from "./ledger";
import { charge, findCharge, Network, NoReply, refundCharge } from "./processor";
import { SHOPPER } from "./seed";

export const REWARD_PERCENT = 5;
export const reward = (cents: number) => Math.round((cents * REWARD_PERCENT) / 100);
export const money = (cents: number) => `$${(cents / 100).toFixed(2)}`;

export class Refused extends Error {
  constructor(message: string, readonly status = 409) {
    super(message);
  }
}

export interface CartLine { sku: string; qty: number; unit_cents: number }
export interface CheckoutRequest { key: string; lines: CartLine[]; useCredit: boolean; network: Network }
export interface CheckoutResult { orderId: number; status: string; repeated: boolean; message: string }

const chargeKey = (orderId: number) => `order-${orderId}`;

const MESSAGES: Record<string, string> = {
  paid: "paid",
  declined: "card declined, nothing was charged",
  unknown: "no reply from the payment provider, so we do not yet know if the card was charged",
  cancelled: "cancelled, nothing was charged",
  pending: "still being processed",
};

const answer = (orderId: number, status: string, repeated: boolean): CheckoutResult => ({
  orderId,
  status,
  repeated,
  message: repeated ? `This is the same payment, not a second one: order ${orderId} is ${status}.` : `Order ${orderId}: ${MESSAGES[status]}.`,
});

async function reserve(c: PoolClient, req: CheckoutRequest, hash: string): Promise<{ id: number; card: number }> {
  let total = 0;
  // Locking rows in SKU order keeps two carts from deadlocking each other.
  for (const line of [...req.lines].sort((a, b) => a.sku.localeCompare(b.sku))) {
    const r = await c.query("SELECT product, option_label, price_cents, stock FROM variants WHERE sku = $1 FOR UPDATE", [line.sku]);
    const v = r.rows[0];
    if (!v) throw new Refused("That item is no longer in the catalog.", 404);
    const name = `${v.product} (${v.option_label})`;
    if (v.price_cents !== line.unit_cents) {
      throw new Refused(`The price of ${name} changed from ${money(line.unit_cents)} to ${money(v.price_cents)}. Nothing was charged.`);
    }
    if (v.stock < line.qty) throw new Refused(`${name} has ${v.stock} left. Nothing was charged.`);
    await c.query("UPDATE variants SET stock = stock - $2 WHERE sku = $1", [line.sku, line.qty]);
    total += v.price_cents * line.qty;
  }
  const credit = req.useCredit ? Math.min(await balance(c, `credit:${SHOPPER}`), total) : 0;
  const order = await c.query(
    "INSERT INTO orders (shopper_id, idempotency_key, request_hash, status, total_cents, credit_cents, card_cents) VALUES ($1,$2,$3,'pending',$4,$5,$6) RETURNING id",
    [SHOPPER, req.key, hash, total, credit, total - credit],
  );
  const id: number = order.rows[0].id;
  for (const line of req.lines) {
    await c.query("INSERT INTO order_lines (order_id, sku, qty, unit_cents) VALUES ($1,$2,$3,$4)", [id, line.sku, line.qty, line.unit_cents]);
  }
  await post(c, id, "hold credit", [[`credit:${SHOPPER}`, -credit], ["hold", credit]]);
  return { id, card: total - credit };
}

/** Moves an unfinished order to its final state once. A second call finds it finished and does nothing. */
export async function settle(orderId: number, outcome: "paid" | "declined" | "cancelled"): Promise<void> {
  await tx(async (c) => {
    const o = (await c.query("SELECT * FROM orders WHERE id = $1 FOR UPDATE", [orderId])).rows[0];
    if (!o || !["pending", "unknown"].includes(o.status)) return;
    await c.query("UPDATE orders SET status = $2 WHERE id = $1", [orderId, outcome]);
    if (outcome !== "paid") {
      await post(c, orderId, "release credit", [["hold", -o.credit_cents], [`credit:${o.shopper_id}`, o.credit_cents]]);
      await c.query("UPDATE variants v SET stock = v.stock + l.qty FROM order_lines l WHERE l.order_id = $1 AND l.sku = v.sku", [orderId]);
      return;
    }
    const brands = await c.query(
      "SELECT v.brand_id, sum(l.qty * l.unit_cents) AS cents FROM order_lines l JOIN variants v USING (sku) WHERE l.order_id = $1 GROUP BY 1 ORDER BY 1",
      [orderId],
    );
    await post(c, orderId, "sale", [
      ["card", -o.card_cents],
      ["hold", -o.credit_cents],
      ...brands.rows.map((b): [string, number] => [`brand:${b.brand_id}`, Number(b.cents)]),
    ]);
    await post(c, orderId, "reward", [["promo", -reward(o.total_cents)], [`credit:${o.shopper_id}`, reward(o.total_cents)]]);
  });
}

export async function checkout(req: CheckoutRequest): Promise<CheckoutResult> {
  const hash = createHash("sha256").update(JSON.stringify([req.lines.map((l) => [l.sku, l.qty, l.unit_cents]), req.useCredit])).digest("hex");
  const earlier = async () => {
    const o = (await pool.query("SELECT id, status, request_hash FROM orders WHERE idempotency_key = $1", [req.key])).rows[0];
    if (!o) return undefined;
    if (o.request_hash !== hash) throw new Refused("That payment key was already used for a different cart.", 422);
    return answer(o.id, o.status, true);
  };
  const before = await earlier();
  if (before) return before;

  let order: { id: number; card: number };
  try {
    order = await tx((c) => reserve(c, req, hash));
  } catch (e) {
    if ((e as { constraint?: string }).constraint === "orders_idempotency_key_key") return (await earlier())!;
    // The same tap may have taken the last unit a moment ago.
    if (e instanceof Refused) {
      const twin = await earlier();
      if (twin) return twin;
    }
    throw e;
  }

  try {
    const outcome = order.card === 0 ? "charged" : await charge(chargeKey(order.id), order.card, req.network);
    await settle(order.id, outcome === "charged" ? "paid" : "declined");
    return answer(order.id, outcome === "charged" ? "paid" : "declined", false);
  } catch (e) {
    if (!(e instanceof NoReply)) throw e;
    await pool.query("UPDATE orders SET status = 'unknown' WHERE id = $1 AND status = 'pending'", [order.id]);
    return answer(order.id, "unknown", false);
  }
}

export async function reconcile(): Promise<string> {
  // A young pending order may still be waiting on the provider, so cancelling it could strand a charge.
  const open = await pool.query(
    "SELECT id FROM orders WHERE status = 'unknown' OR (status = 'pending' AND created_at < now() - interval '1 minute') ORDER BY id",
  );
  const notes: string[] = [];
  for (const { id } of open.rows) {
    const charged = await findCharge(chargeKey(id));
    await settle(id, charged ? "paid" : "cancelled");
    notes.push(charged ? `order ${id}: the provider has the charge, marked paid` : `order ${id}: the provider has no charge, cancelled`);
  }
  return notes.length ? `Reconciled. ${notes.join("; ")}.` : "Nothing to reconcile: every order has a known result.";
}

/** Returns one unit of one order line. */
export async function refund(orderId: number, lineId: number, key: string): Promise<string> {
  return tx(async (c) => {
    const o = (await c.query("SELECT * FROM orders WHERE id = $1 FOR UPDATE", [orderId])).rows[0];
    if (!o) throw new Refused("No such order.", 404);
    const done = await c.query("SELECT order_id, line_id FROM refunds WHERE idempotency_key = $1", [key]);
    if (done.rowCount) {
      if (done.rows[0].order_id !== orderId || done.rows[0].line_id !== lineId) throw new Refused("That refund key was already used.", 422);
      return `This refund was already made. Nothing was sent back twice.`;
    }
    if (o.status !== "paid") throw new Refused(`Order ${orderId} is ${o.status}; only a paid order can be refunded.`);
    const line = (
      await c.query("SELECT l.*, v.brand_id FROM order_lines l JOIN variants v USING (sku) WHERE l.id = $1 AND l.order_id = $2", [lineId, orderId])
    ).rows[0];
    if (!line || line.refunded_qty >= line.qty) throw new Refused("Nothing left to refund on that line.");

    const amount: number = line.unit_cents;
    const units = (await c.query("SELECT sum(refunded_qty)::int AS n, sum(refunded_qty * unit_cents) AS cents FROM order_lines WHERE order_id = $1", [orderId])).rows[0];
    const before = Number(units.cents);
    // Difference of rounded totals, so several part refunds take back exactly what was earned.
    const earned = reward(before + amount) - reward(before);
    const credit = `credit:${o.shopper_id}`;
    const held = await balance(c, credit);
    // Reward credit already spent cannot be taken back from credit, so it comes off the refund.
    const spentFirst = Math.max(0, earned - held);
    const card = Math.min(amount - spentFirst, o.card_cents - o.card_refunded_cents);
    const toCredit = amount - spentFirst - card;
    const takeBack = Math.min(earned, held + toCredit);
    const shortfall = earned - takeBack;
    const toShopperCredit = amount - card - shortfall;

    await c.query("UPDATE order_lines SET refunded_qty = refunded_qty + 1 WHERE id = $1", [lineId]);
    await c.query("UPDATE orders SET card_refunded_cents = card_refunded_cents + $2 WHERE id = $1", [orderId, card]);
    await c.query("INSERT INTO refunds VALUES ($1,$2,$3,$4,$5)", [key, orderId, lineId, card, toShopperCredit]);
    await post(c, orderId, `refund ${randomUUID().slice(0, 8)}`, [
      [`brand:${line.brand_id}`, -amount],
      ["card", card],
      [credit, toShopperCredit],
      [credit, -takeBack],
      ["promo", takeBack],
      ["promo", shortfall],
    ]);
    if (card > 0) await refundCharge(`refund-${key}`, chargeKey(orderId), card);
    const kept = shortfall ? ` ${money(shortfall)} of reward credit was already spent, so it came off the refund.` : "";
    return `Refunded ${money(card)} to the card and ${money(toShopperCredit)} to store credit, and took back ${money(takeBack)} of reward.${kept}`;
  });
}
