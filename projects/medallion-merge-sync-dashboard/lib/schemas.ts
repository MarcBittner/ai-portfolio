import { z } from "zod";

export const SOURCES = ["crm", "ads", "timesheets"] as const;
export const SourceId = z.enum(SOURCES);
export type SourceId = z.infer<typeof SourceId>;

export const RawCrm = z.object({
  "Deal ID": z.string().min(1),
  Client: z.string().min(1),
  Amount: z.string(),
  Stage: z.string(),
  "Updated At": z.string(),
});
export const RawAds = z.object({
  campaign_id: z.string().min(1),
  client_name: z.string().min(1),
  day: z.string(),
  cost_micros: z.number().int().nonnegative(),
  updated_at: z.string(),
});
export const RawTimesheet = z.object({
  entry_id: z.string().min(1),
  client: z.string().min(1),
  work_date: z.string(),
  hours: z.string(),
  updated_at: z.string(),
});
export type RawCrm = z.infer<typeof RawCrm>;
export type RawAds = z.infer<typeof RawAds>;
export type RawTimesheet = z.infer<typeof RawTimesheet>;
export type RawRow = RawCrm | RawAds | RawTimesheet;

export const Stage = z.enum(["open", "won", "lost"]);
export type Stage = z.infer<typeof Stage>;

export const SilverDeal = z.object({
  deal_id: z.string(),
  client: z.string(),
  amount_usd: z.number(),
  stage: Stage,
  updated_at: z.string(),
});
export const SilverSpend = z.object({
  campaign_id: z.string(),
  client: z.string(),
  day: z.string(),
  spend_usd: z.number(),
  updated_at: z.string(),
});
export const SilverHours = z.object({
  entry_id: z.string(),
  client: z.string(),
  day: z.string(),
  hours: z.number(),
  updated_at: z.string(),
});
export type SilverDeal = z.infer<typeof SilverDeal>;
export type SilverSpend = z.infer<typeof SilverSpend>;
export type SilverHours = z.infer<typeof SilverHours>;

export const GoldClientMonth = z.object({
  client_month: z.string(),
  client: z.string(),
  month: z.string(),
  won_usd: z.number(),
  open_usd: z.number(),
  spend_usd: z.number(),
  hours: z.number(),
});
export type GoldClientMonth = z.infer<typeof GoldClientMonth>;

export const DashboardFilter = z.object({
  client: z.string().optional(),
  month: z.string().regex(/^\d{4}-\d{2}$/).optional(),
});
export type DashboardFilter = z.infer<typeof DashboardFilter>;

export const BatchId = z.enum(["export-1", "export-2"]);
export type BatchId = z.infer<typeof BatchId>;
export const DataPath = z.enum(["mock", "live-shaped"]);
export type DataPath = z.infer<typeof DataPath>;
