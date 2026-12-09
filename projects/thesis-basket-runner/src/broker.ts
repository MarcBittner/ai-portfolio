export type Side = "buy" | "sell";
export interface Order { clientOrderId: string; sym: string; side: Side; qtyMilli: number; priceCents: number }
export interface BrokerOrder extends Order { brokerId: string; filledMilli: number; status: "filled" | "partial" | "rejected" }

export type Fault = "timeout_after_accept" | "unavailable" | "reject" | "partial" | "crash_after_accept";

export class BrokerTimeout extends Error {}
export class BrokerUnavailable extends Error {}
export class ProcessCrash extends Error {}

export const value = (qtyMilli: number, priceCents: number) => Math.round((qtyMilli * priceCents) / 1000);

/**
 * Paper broker. It deliberately does NOT de-duplicate on clientOrderId, so any
 * duplicate order is visible and preventing it is entirely the caller's job.
 */
export class PaperBroker {
  orders: BrokerOrder[] = [];
  cashCents: number;
  positions = new Map<string, number>();
  private faults: (Fault | null)[] = [];
  private lookupDown = 0;

  constructor(cashCents: number) { this.cashCents = cashCents; }

  /** faults[i] applies to the i-th submit call from now on. */
  inject(faults: (Fault | null)[], lookupDown = 0) { this.faults = [...faults]; this.lookupDown = lookupDown; }

  submit(o: Order): BrokerOrder {
    const fault = this.faults.shift() ?? null;
    if (fault === "unavailable") throw new BrokerUnavailable("503 from broker");
    let filled = fault === "reject" ? 0 : fault === "partial" ? Math.floor(o.qtyMilli / 2) : o.qtyMilli;
    const held = this.positions.get(o.sym) ?? 0;
    if (o.side === "sell") filled = Math.min(filled, held);
    else if (value(filled, o.priceCents) > this.cashCents) filled = 0;
    const sign = o.side === "buy" ? 1 : -1;
    this.positions.set(o.sym, held + sign * filled);
    this.cashCents -= sign * value(filled, o.priceCents);
    const rec: BrokerOrder = {
      ...o, brokerId: `B${this.orders.length + 1}`, filledMilli: filled,
      status: filled === 0 ? "rejected" : filled < o.qtyMilli ? "partial" : "filled",
    };
    this.orders.push(rec);
    if (fault === "timeout_after_accept") throw new BrokerTimeout("no response (order may or may not exist)");
    if (fault === "crash_after_accept") throw new ProcessCrash("worker died before recording the reply");
    return rec;
  }

  lookup(clientOrderId: string): BrokerOrder | undefined {
    if (this.lookupDown > 0) {
      this.lookupDown--;
      throw new BrokerUnavailable("order status endpoint is down");
    }
    return this.orders.find((o) => o.clientOrderId === clientOrderId);
  }
}
