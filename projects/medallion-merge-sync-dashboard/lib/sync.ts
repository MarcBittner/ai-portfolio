import { mergeInto } from "./merge";
import type { Warehouse } from "./pipeline";
import type { ReadModel } from "./store";
import { GoldClientMonth, SilverDeal } from "./schemas";

export type SyncResult = { deals: ReturnType<typeof mergeInto>; gold: ReturnType<typeof mergeInto>; rowsInReadModel: number };

export function syncToReadModel(w: Warehouse, rm: ReadModel): SyncResult {
  const dealMap = new Map(rm.deals.map((d) => [d.deal_id, d]));
  const goldMap = new Map(rm.gold.map((g) => [g.client_month, { ...g, updated_at: "" }]));
  const deals = mergeInto(dealMap, [...w.deals.values()].map((d) => SilverDeal.parse(d)), (d) => d.deal_id);
  const goldIn = [...w.gold.values()].map((g) => ({ ...GoldClientMonth.parse(g), updated_at: g.updated_at }));
  const gold = mergeInto(goldMap, goldIn, (g) => g.client_month, (a, b) => JSON.stringify({ ...a, updated_at: 0 }) !== JSON.stringify({ ...b, updated_at: 0 }));
  for (const k of [...goldMap.keys()]) if (!w.gold.has(k)) goldMap.delete(k);
  rm.deals = [...dealMap.values()];
  rm.gold = [...goldMap.values()].map(({ updated_at: _u, ...rest }) => rest);
  if (deals.inserted + deals.updated + gold.inserted + gold.updated > 0) {
    rm.syncCount++;
    rm.syncedAt = new Date().toISOString();
  }
  return { deals, gold, rowsInReadModel: rm.deals.length + rm.gold.length };
}
