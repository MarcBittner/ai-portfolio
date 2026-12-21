import { filterGold, topDeals, totals } from "./domain";
import { TABLES } from "./governance";
import { DashboardFilter } from "./schemas";
import { state } from "./store";

export const repository = {
  summary(input: unknown) {
    const f = DashboardFilter.parse(input);
    const rows = filterGold(state().readModel.gold, f);
    return { totals: totals(rows), rows: rows.sort((a, b) => a.client.localeCompare(b.client) || a.month.localeCompare(b.month)) };
  },
  clients(): string[] {
    return [...new Set(state().readModel.gold.map((g) => g.client))].sort();
  },
  months(): string[] {
    return [...new Set(state().readModel.gold.map((g) => g.month))].sort();
  },
  deals(input: unknown) {
    const f = DashboardFilter.parse(input);
    return topDeals(state().readModel.deals, f.client, 8);
  },
  counts() {
    const s = state();
    const w = s.warehouse;
    const rows: Record<string, number> = {
      bronze_crm: w.bronze.crm.size,
      bronze_ads: w.bronze.ads.size,
      bronze_timesheets: w.bronze.timesheets.size,
      silver_deals: w.deals.size,
      silver_spend: w.spend.size,
      silver_hours: w.hours.size,
      gold_client_month: w.gold.size,
    };
    return {
      warehouse: TABLES.map((t) => ({ table: t.table, layer: t.layer, owner: t.owner, rows: rows[t.table] })),
      readModel: { deals: s.readModel.deals.length, gold: s.readModel.gold.length, syncs: s.readModel.syncCount, syncedAt: s.readModel.syncedAt },
    };
  },
  runs() {
    return state().runs.slice(-8).reverse();
  },
};
