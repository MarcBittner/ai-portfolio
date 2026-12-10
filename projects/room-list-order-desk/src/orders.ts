import { Product, SupplierId, SUPPLIERS } from "./catalog";
import { Line, packsFor } from "./roomlist";

export type State = "draft" | "submitting" | "retry wait" | "confirmed" | "shipped" | "delivered" | "dead letter" | "needs re-approval";
export interface Item { sku: string; name: string; room: string; orderedQty: number; unit: string; unitCents: number }
export interface Event { at: number; state: State; note: string }
export interface Order {
  id: string; supplier: SupplierId; supplierName: string; state: State; items: Item[]; totalCents: number;
  approvedCents: number; attempts: number; idempotencyKey: string; nextAttemptAt: number | null; events: Event[];
}
export type Fault = "none" | "flaky" | "down";

export const MAX_ATTEMPTS = 4;
export const backoffSeconds = (attempt: number): number => 30 * 2 ** (attempt - 1);

/** Simulated supplier API. Remembers idempotency keys, so a repeated submit never creates a second order. */
export class SupplierApi {
  private accepted = new Map<string, string>();
  private calls = new Map<string, number>();
  faults: Record<SupplierId, Fault> = { northgate: "none", harbor: "flaky", alder: "down" };
  submit(o: Order): { ok: true; ref: string } | { ok: false; error: string } {
    const seen = this.accepted.get(o.idempotencyKey);
    if (seen) return { ok: true, ref: seen };
    const n = (this.calls.get(o.idempotencyKey) ?? 0) + 1;
    this.calls.set(o.idempotencyKey, n);
    const fault = this.faults[o.supplier];
    if (fault === "down") return { ok: false, error: "503 from supplier" };
    const ref = `${o.supplier.slice(0, 2).toUpperCase()}-${1000 + this.accepted.size}`;
    if (fault === "flaky" && n === 1) return { ok: false, error: "timeout after 10s" };
    if (fault === "flaky" && n === 2) {
      this.accepted.set(o.idempotencyKey, ref);
      return { ok: false, error: "connection reset after the supplier accepted" };
    }
    this.accepted.set(o.idempotencyKey, ref);
    return { ok: true, ref };
  }
  get acceptedCount(): number { return this.accepted.size; }
}

const total = (items: Item[]): number => items.reduce((s, i) => s + Math.round(i.orderedQty * i.unitCents), 0);

export class Workflow {
  orders: Order[] = [];
  clock = 0;
  constructor(readonly api: SupplierApi = new SupplierApi(), readonly log: (e: object) => void = () => {}) {}

  private move(o: Order, state: State, note: string): void {
    o.state = state;
    o.events.push({ at: this.clock, state, note });
    this.log({ msg: "order.transition", order: o.id, supplier: o.supplier, state, attempt: o.attempts, note });
  }

  /** One purchase order per supplier. */
  draft(lines: Line[], catalog: Map<string, Product>, listId: string): Order[] {
    const bySupplier = new Map<SupplierId, Item[]>();
    for (const l of lines) {
      if (l.status !== "matched" || !l.sku) continue;
      const p = catalog.get(l.sku)!;
      const items = bySupplier.get(p.supplier) ?? [];
      items.push({ sku: p.sku, name: p.name, room: l.room, orderedQty: packsFor(p, l.qty!).orderedQty, unit: p.unit, unitCents: p.priceCents });
      bySupplier.set(p.supplier, items);
    }
    this.orders = [...bySupplier].map(([supplier, items], i) => {
      const o: Order = {
        id: `PO-${i + 1}`, supplier, supplierName: SUPPLIERS[supplier], state: "draft", items, totalCents: total(items),
        approvedCents: total(items), attempts: 0, idempotencyKey: `${listId}:${supplier}`, nextAttemptAt: null, events: [],
      };
      this.move(o, "draft", `${items.length} item(s)`);
      return o;
    });
    return this.orders;
  }

  private attempt(o: Order): void {
    o.attempts += 1;
    this.move(o, "submitting", `attempt ${o.attempts} with key ${o.idempotencyKey}`);
    const r = this.api.submit(o);
    if (r.ok) {
      o.nextAttemptAt = null;
      this.move(o, "confirmed", `supplier reference ${r.ref}`);
    } else if (o.attempts >= MAX_ATTEMPTS) {
      o.nextAttemptAt = null;
      this.move(o, "dead letter", `${r.error}; gave up after ${o.attempts} attempts`);
    } else {
      const wait = backoffSeconds(o.attempts);
      o.nextAttemptAt = this.clock + wait;
      this.move(o, "retry wait", `${r.error}; retry in ${wait}s`);
    }
  }

  submitAll(): void {
    for (const o of this.orders) if (o.state === "draft") this.attempt(o);
  }

  /** Jumps the simulated clock to the next due retry or shipment step. */
  tick(): void {
    const due = this.orders.filter((o) => o.state === "retry wait").map((o) => o.nextAttemptAt!);
    if (due.length) {
      this.clock = Math.min(...due);
      for (const o of this.orders) if (o.state === "retry wait" && o.nextAttemptAt! <= this.clock) this.attempt(o);
      return;
    }
    this.clock += 86_400;
    for (const o of this.orders) {
      if (o.state === "confirmed") this.move(o, "shipped", "carrier picked up");
      else if (o.state === "shipped") this.move(o, "delivered", "signed for on site");
    }
  }

  replay(id: string): boolean {
    const o = this.orders.find((x) => x.id === id);
    if (!o || o.state !== "dead letter") return false;
    this.api.faults[o.supplier] = "none";
    o.attempts = 0;
    this.attempt(o);
    return true;
  }

  approve(id: string): boolean {
    const o = this.orders.find((x) => x.id === id);
    if (!o || o.state !== "needs re-approval") return false;
    o.approvedCents = o.totalCents;
    this.move(o, "draft", "new total approved");
    return true;
  }

  /** Only unsent orders are repriced; a confirmed order keeps the price the supplier accepted. */
  reprice(catalog: Map<string, Product>, threshold = 0.05): { order: string; before: number; after: number; held: boolean }[] {
    const changes = [];
    for (const o of this.orders) {
      if (o.state !== "draft" && o.state !== "needs re-approval") continue;
      const before = o.totalCents;
      o.items = o.items.map((i) => ({ ...i, unitCents: catalog.get(i.sku)!.priceCents }));
      o.totalCents = total(o.items);
      if (o.totalCents === before) continue;
      const held = o.totalCents - o.approvedCents > o.approvedCents * threshold;
      if (held && o.state === "draft") this.move(o, "needs re-approval", "price rose more than 5% since approval");
      else if (!held && o.state === "needs re-approval") this.move(o, "draft", "price back within 5%");
      changes.push({ order: o.id, before, after: o.totalCents, held });
    }
    return changes;
  }
}
