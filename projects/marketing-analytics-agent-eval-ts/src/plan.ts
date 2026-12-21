export const METRICS = ["customers", "revenue", "aov", "conversion"] as const;
export const DIMENSIONS = ["region", "segment", "channel"] as const;
export const FILTERS = ["opted_in", "lapsed"] as const;
export const REGION_VALUES = ["north", "south", "east", "west"] as const;

export type Metric = (typeof METRICS)[number];
export type Dimension = (typeof DIMENSIONS)[number];

export interface Plan {
  metric: Metric;
  groupBy: Dimension | null;
  filters: { opted_in?: boolean; lapsed?: boolean; region?: string };
}

export type PlanCheck = { ok: true; plan: Plan } | { ok: false; reason: string };

// The seam between model output and the engine: anything not on the allow-list is rejected, never coerced.
export function validatePlan(raw: unknown): PlanCheck {
  if (typeof raw !== "object" || raw === null) return { ok: false, reason: "plan is not an object" };
  const o = raw as Record<string, unknown>;
  if (!METRICS.includes(o.metric as Metric)) return { ok: false, reason: `unknown metric ${JSON.stringify(o.metric)}` };
  const groupBy = o.groupBy ?? null;
  if (groupBy !== null && !DIMENSIONS.includes(groupBy as Dimension)) return { ok: false, reason: `unknown column ${JSON.stringify(groupBy)}` };
  const f = (o.filters ?? {}) as Record<string, unknown>;
  const filters: Plan["filters"] = {};
  for (const [k, v] of Object.entries(f)) {
    if (k === "opted_in" || k === "lapsed") {
      if (typeof v !== "boolean") return { ok: false, reason: `filter ${k} must be boolean` };
      filters[k] = v;
    } else if (k === "region") {
      if (!REGION_VALUES.includes(v as never)) return { ok: false, reason: `unknown region ${JSON.stringify(v)}` };
      filters.region = v as string;
    } else return { ok: false, reason: `unknown filter ${k}` };
  }
  if (groupBy === "channel" && o.metric !== "conversion") return { ok: false, reason: "channel grouping only exists for conversion" };
  if (o.metric === "conversion" && groupBy !== null && groupBy !== "channel") return { ok: false, reason: "conversion can only be grouped by channel" };
  return { ok: true, plan: { metric: o.metric as Metric, groupBy: groupBy as Dimension | null, filters } };
}
