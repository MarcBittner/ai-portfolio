import { RawAds, RawCrm, RawTimesheet, SilverDeal, SilverHours, SilverSpend, type Stage } from "./schemas";

const cleanClient = (s: string) =>
  s.trim().toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase());

const STAGE: Record<string, Stage> = { open: "open", "closed won": "won", "closed lost": "lost" };

export function normalizeDeal(input: unknown): SilverDeal {
  const r = RawCrm.parse(input);
  const stage = STAGE[r.Stage.trim().toLowerCase()];
  if (!stage) throw new Error(`unknown stage "${r.Stage}"`);
  return SilverDeal.parse({
    deal_id: r["Deal ID"],
    client: cleanClient(r.Client),
    amount_usd: Number(r.Amount.replace(/[$,]/g, "")),
    stage,
    updated_at: r["Updated At"],
  });
}

export function normalizeSpend(input: unknown): SilverSpend {
  const r = RawAds.parse(input);
  return SilverSpend.parse({
    campaign_id: r.campaign_id,
    client: cleanClient(r.client_name),
    day: r.day,
    spend_usd: r.cost_micros / 1_000_000,
    updated_at: r.updated_at,
  });
}

export function normalizeHours(input: unknown): SilverHours {
  const r = RawTimesheet.parse(input);
  return SilverHours.parse({
    entry_id: r.entry_id,
    client: cleanClient(r.client),
    day: r.work_date,
    hours: Number(r.hours),
    updated_at: r.updated_at,
  });
}
