export type Decision = "scale" | "queue" | "fix" | "test" | "stop";
export interface Arm { units: number; successes: number; giveaways: number }
export interface Safety { name: string; checked: number; bad: number; limit_pct: number }
export interface Pilot {
  id: string; name: string; team: string; unit_name: string; success_name: string; claim: number; claim_basis: string;
  comparison: "random" | "before" | "none"; ai: Arm; control: Arm | null; annual_units: number;
  value_kind: "orders" | "hours"; orders_per_success: number | null; minutes_per_success: number; hourly_cost: number;
  budget_cut: number; run_cost: number; setup_cost: number; build_weeks: number; safety: Safety | null;
  takes_from: string | null;
}
export interface Economics { order_value: number; product_cost_pct: number; payment_fee_pct: number; shipping_cost: number }
export interface Limits { build_weeks: number; cash: number; rollouts_per_team: number; sureness: "95" | "80" | "middle" }
export interface Desk { economics: Economics; limits: Limits; pilots: Pilot[] }
export interface About { name: string; team: string; unit_name: string; success_name: string; takes_from: string | null }
export interface Sample extends Desk { note: { about: About; note: string; reply: string }; model: boolean }
export interface Row {
  id: string; decision: Decision; reason: string; also: string[]; counted: number; net_mid: number | null;
  net_low: number | null; rate_ai: number; rate_control: number | null; lift: number | null; lift_low: number | null;
  lift_high: number | null; break_even_lift: number | null; break_even_margin: number | null; hours_mid: number | null;
  bridge: { key: string; amount: number; label: string }[]; removed_units: number; why: string; next_step: string;
  live_weeks: number;
}
export interface Review {
  pilots: Row[]; claimed_total: number; stands_total: number; plan_total: number; used_weeks: number; used_cash: number;
  order_margin: number; memo: string;
}
export interface Field { value: number | string; quote: string; by: "model" | "rules"; other?: number | string; label: string }
export interface Reading {
  source: "model" | "rules"; model_problem: string | null; value_kind: "orders" | "hours"; fields: Record<string, Field>;
  refused: { field: string; value: string; why: string }[]; missing: { field: string; label: string; question: string }[];
}
