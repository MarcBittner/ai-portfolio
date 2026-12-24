// Custom node: create one ERP invoice per paid order.
import type { CustomNode, ExecuteContext, Item, Property } from "./contract.js";

export type Settings = {
  idempotencyKey: "none" | "deliveryId" | "customerAmount" | "orderId";
  onTimeout: "retry" | "lookup";
  retryWait: "immediate" | "retryAfter";
  onFailure: "drop" | "errorQueue";
};

export const AS_BUILT: Settings = { idempotencyKey: "none", onTimeout: "retry", retryWait: "immediate", onFailure: "drop" };
export const HARDENED: Settings = { idempotencyKey: "orderId", onTimeout: "lookup", retryWait: "retryAfter", onFailure: "errorQueue" };

export const PROPERTIES: Property[] = [
  { displayName: "Idempotency key", name: "idempotencyKey", type: "options", default: "none", options: [
    { name: "None", value: "none", description: "Every delivery creates an invoice" },
    { name: "Webhook delivery ID", value: "deliveryId", description: "New for every delivery" },
    { name: "Customer + amount", value: "customerAmount", description: "Looks unique, is not" },
    { name: "Order ID", value: "orderId", description: "One invoice per order" }] },
  { displayName: "On timeout", name: "onTimeout", type: "options", default: "retry", options: [
    { name: "Retry the create", value: "retry", description: "Assumes nothing was written" },
    { name: "Look up the order, then retry", value: "lookup", description: "Asks the ERP what it has first" }] },
  { displayName: "Wait between tries", name: "retryWait", type: "options", default: "immediate", options: [
    { name: "None", value: "immediate", description: "Three tries back to back" },
    { name: "Honour Retry-After", value: "retryAfter", description: "Waits as long as the ERP asks" }] },
  { displayName: "When all tries fail", name: "onFailure", type: "options", default: "drop", options: [
    { name: "End the execution", value: "drop", description: "The order stays only in the log" },
    { name: "Send to error queue", value: "errorQueue", description: "Kept with its input for replay" }] },
];

/** Claim must be atomic: two executions of one workflow can run at the same moment. */
export interface ClaimStore { claim(key: string): boolean; release(key: string): void }

export class MemoryClaims implements ClaimStore {
  private keys = new Set<string>();
  claim(key: string) {
    if (this.keys.has(key)) return false;
    this.keys.add(key);
    return true;
  }
  release(key: string) { this.keys.delete(key); }
}

const TRIES = 3;

export class ErpCreateInvoice implements CustomNode {
  description = { displayName: "ERP: Create Invoice", name: "erpCreateInvoice", version: 1, properties: PROPERTIES };

  constructor(private claims: ClaimStore, private erpUrl: string, private timeoutMs: number) {}

  async execute(this: ExecuteContext & { node: ErpCreateInvoice }): Promise<Item[][]> {
    const out: Item[] = [];
    for (const { json } of this.getInputData()) out.push({ json: await this.node.createOne(this, json) });
    return [out];
  }

  private async createOne(ctx: ExecuteContext, order: Record<string, any>): Promise<Record<string, any>> {
    const p = (name: keyof Settings) => ctx.getNodeParameter(name);
    const key = {
      none: null,
      deliveryId: `delivery:${order.deliveryId}`,
      customerAmount: `sale:${order.customer}:${order.amount}`,
      orderId: `order:${order.orderId}`,
    }[p("idempotencyKey") as Settings["idempotencyKey"]];
    const log = (message: string) => ctx.logger.info(message);
    if (key && !this.claims.claim(key)) {
      log(`Skipped: ${key} is already claimed`);
      return { ...order, status: "skipped" };
    }

    const invoicesUrl = `${this.erpUrl}/invoices`;
    const lookup = async () => {
      const found = await ctx.helpers.httpRequest({
        method: "GET", url: `${invoicesUrl}?externalRef=${encodeURIComponent(order.orderId)}`, timeout: this.timeoutMs });
      const invoice = found.body.invoices?.[0];
      log(invoice ? `Lookup: ${invoice.number} already exists` : "Lookup: no invoice for this order");
      return invoice;
    };

    let reason = "";
    let unknown = false; // true while the ERP may hold an invoice we never heard about
    for (let attempt = 1; attempt <= TRIES; attempt++) {
      if (unknown && p("onTimeout") === "lookup") {
        const invoice = await lookup();
        if (invoice) return { ...order, status: "created", invoice: invoice.number };
        unknown = false;
      }
      try {
        const res = await ctx.helpers.httpRequest({
          method: "POST", url: invoicesUrl, timeout: this.timeoutMs,
          body: { externalRef: order.orderId, customer: order.customer, amount: order.amount, taxId: order.taxId } });
        if (res.statusCode === 201) {
          log(`Try ${attempt}: 201 ${res.body.number}`);
          return { ...order, status: "created", invoice: res.body.number };
        }
        reason = `${res.statusCode} ${res.body.error}`;
        log(`Try ${attempt}: ${reason}`);
        if (res.statusCode !== 429) break; // the same data gets the same refusal
        if (p("retryWait") === "retryAfter" && attempt < TRIES) {
          const seconds = Math.min(Number(res.headers["retry-after"]) || 1, 5);
          log(`Waiting ${seconds}s (Retry-After)`);
          await new Promise((done) => setTimeout(done, seconds * 1000));
        }
      } catch {
        unknown = true;
        reason = `No answer within ${this.timeoutMs} ms`;
        log(`Try ${attempt}: ${reason}`);
      }
    }
    if (unknown && p("onTimeout") === "lookup") {
      const invoice = await lookup();
      if (invoice) return { ...order, status: "created", invoice: invoice.number };
      unknown = false;
    }

    // Release only when nothing was created; an unknown outcome keeps the key so a replay cannot bill again.
    if (key && !unknown) this.claims.release(key);
    const parked = p("onFailure") === "errorQueue";
    log(parked ? "Sent to the error queue" : "Execution ended with an error. Nothing will retry it");
    return { ...order, status: parked ? "parked" : "failed", reason };
  }
}
