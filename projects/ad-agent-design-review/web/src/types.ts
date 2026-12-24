export type Placement = { at: string; use: string };
export type Step = {
  id: string; kind: "read" | "model" | "act" | "reply" | "memory"; what: string; title: string; from: string[];
  known: boolean; fallback: string; must_have: boolean; outside_text: boolean; ms: number;
};
export type Finding = { rule: string; rule_title: string; origin: string; sink: string; path: string[]; title: string; why: string };
export type LimitKey = "p95_ms" | "monthly_usd" | "reviewer_hours_per_day";
export type Figures = Record<LimitKey, number>;
export type Named = Placement & { title: string; why: string };
export type Parts = { build_weeks: number; attach_weeks: number; running_usd: number };
export type Advice = {
  state: "ready" | "fix" | "limits" | "stuck"; adds: Placement[]; removes: Placement[]; first_year_usd: number; after?: Figures;
  parts?: Parts;
  options: (Placement & { fits: boolean; why: string })[];
  nearest: { limit: LimitKey; now: number; needs: number; controls: Placement[] }[];
  together: { needs: Partial<Figures>; controls: Placement[] } | null;
  stuck: { origin: string; sink: string; title: string; advice: string }[];
};
export type Review = {
  name: string; goal: string; asks: string; data_region: string; runs_per_day: number; state: "blocked" | "over" | "ready";
  steps: Step[]; findings: Finding[]; metrics: Figures; limits: Figures; over: LimitKey[]; placed: Placement[]; weak: Named[];
  ignored: Named[]; unknown: string[]; assumed: string[]; advice: Advice;
};
export type Replay = { caller: string; count: number; events: { step: string; text: string; breach: boolean; stopped: boolean }[]; breaches: string[][] };
export type Roadmap = {
  order: { use: string; starts: number; ends: number; releases: string[]; week_usd: number; asked_by: string[]; why: string }[];
  value_usd: number; popular_usd: number; popular: string[]; horizon: number;
  skip: { use: string; why: string }[];
  designs: { name: string; value_per_month: number; week: number | null; why: string }[];
};
export type Start = { designs: string[]; notes: string; controls: Record<string, { title: string; does: string; leaves: string; weeks: number }>; figures: Rates };
export type Rates = {
  week_usd: number; reviewer_usd_hour: number; review_minutes: number; attach_weeks: number; pinned_price: number; pinned_ms: number;
  models: { name: string; usd_in: number; usd_out: number; ms: number }[];
};
export type Settings = { built: string[]; weeks: Record<string, number> };
