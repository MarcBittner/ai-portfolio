import type { DashboardFilter, GoldClientMonth, SilverDeal } from "./schemas";

export function filterGold(rows: GoldClientMonth[], f: DashboardFilter): GoldClientMonth[] {
  return rows.filter((r) => (!f.client || r.client === f.client) && (!f.month || r.month === f.month));
}

export type Totals = { won_usd: number; open_usd: number; spend_usd: number; hours: number; spend_per_won_dollar: number | null };

export function totals(rows: GoldClientMonth[]): Totals {
  const t = rows.reduce(
    (a, r) => ({ won_usd: a.won_usd + r.won_usd, open_usd: a.open_usd + r.open_usd, spend_usd: a.spend_usd + r.spend_usd, hours: a.hours + r.hours }),
    { won_usd: 0, open_usd: 0, spend_usd: 0, hours: 0 },
  );
  const round = (n: number) => Math.round(n * 100) / 100;
  return {
    won_usd: round(t.won_usd),
    open_usd: round(t.open_usd),
    spend_usd: round(t.spend_usd),
    hours: round(t.hours),
    spend_per_won_dollar: t.won_usd > 0 ? Math.round((t.spend_usd / t.won_usd) * 1000) / 1000 : null,
  };
}

export function topDeals(deals: SilverDeal[], client: string | undefined, n: number): SilverDeal[] {
  return deals
    .filter((d) => !client || d.client === client)
    .sort((a, b) => b.amount_usd - a.amount_usd || a.deal_id.localeCompare(b.deal_id))
    .slice(0, n);
}
