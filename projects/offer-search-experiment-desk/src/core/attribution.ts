import type { Offer } from "./catalog.js";
import type { Variant } from "./search.js";

export const WINDOW_DAYS = 7;
export type Click = { id: string; offerId: string; title: string; store: string; variant: Variant; day: number };
export type Order = { orderId: string; clickId: string; amount: number; day: number };
export type Outcome = { orderId: string; clickId: string; status: "credited" | "duplicate" | "expired" | "unknown click"; commission: number; cashback: number; variant?: Variant };

export class Ledger {
  clicks: Click[] = [];
  outcomes: Outcome[] = [];
  private credited = new Set<string>();

  constructor(private lookup: (id: string) => Offer) {}

  click(offerId: string, variant: Variant, day = 0): Click {
    const offer = this.lookup(offerId);
    const click = { id: `clk_${(this.clicks.length + 1).toString().padStart(4, "0")}`, offerId, title: offer.title, store: offer.store, variant, day };
    this.clicks.push(click);
    return click;
  }

  /* Stores retry postbacks, so the order id is the idempotency key. */
  postback(order: Order): Outcome {
    const click = this.clicks.find((c) => c.id === order.clickId);
    let status: Outcome["status"] = "credited";
    if (!click) status = "unknown click";
    else if (this.credited.has(order.orderId)) status = "duplicate";
    else if (order.day - click.day > WINDOW_DAYS) status = "expired";
    const offer = click && status === "credited" ? this.lookup(click.offerId) : undefined;
    const cents = (pct: number) => Math.round(order.amount * pct) / 100;
    const outcome: Outcome = {
      orderId: order.orderId, clickId: order.clickId, status, variant: click?.variant,
      commission: offer ? cents(offer.commissionPct) : 0,
      cashback: offer ? cents(offer.cashbackPct) : 0,
    };
    if (offer) this.credited.add(order.orderId);
    this.outcomes.push(outcome);
    return outcome;
  }
}
