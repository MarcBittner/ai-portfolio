// Lambda-shaped handler: a batch of price-change events in, a result per event out. Safe to redeliver.
import type { PriceTable } from "./store.ts";

export type PriceEvent = { seq: number; tenant: string; store: string; sku: string; price_mills: number; version: number };

export function handler(event: { records: PriceEvent[] }, table: PriceTable) {
  return event.records.map((r) => ({
    seq: r.seq,
    result: table.put({ pk: `TENANT#${r.tenant}#STORE#${r.store}`, sk: `SKU#${r.sku}`, priceMills: r.price_mills, version: r.version }),
  }));
}
