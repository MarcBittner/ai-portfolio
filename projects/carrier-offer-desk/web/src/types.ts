export type Kind = "yes" | "ask" | "too_low" | "no_truck" | "unclear" | "ignore";
export interface Reading {
  kind: Kind; amount: number | null; ready: number | null; quote: string; by: "rules" | "model" | "person";
  note: string; hold: string | null; other: Reading | null;
}
export interface Carrier { name: string; authority_days: number; cargo_cover: number }
export interface Reply { carrier: Carrier; offer: number; text: string; reading: Reading; settled: Reading | null; sample: boolean }
export interface Load {
  lane: string; freight: string; miles: number; start: number; cover_by: number; pickup: number; minutes_per_call: number;
  customer_pays: number; margin_pct: number; miss_cost: number;
}
export interface State { load: Load; log: string; replies: Reply[] }
export interface Advice {
  kind: "offer" | "take" | "book" | "settle" | "missed"; offer: number | null; who: string | null; headline: string;
  approval: string[]; yes_chance: number | null; why: string[];
}
export interface Effect {
  kind: Kind; amount: number | null; effect: string; blocked: string | null; held: string | null; takeable: boolean;
  price: number | null; rate_after: number; ordinary_after: number;
}
export interface Desk {
  now: number; calls_left: number; lane_rate: number; lane_spread_pct: number; log_rows: number; rate: number;
  band: [number, number]; ordinary: number; truck_share: number; buy_limit: number; advice: Advice; next_offers: number[];
  cover_chance: number; expected_cost: number; lane_only_offer: number | null; every_no_offer: number | null;
  chart_rates: number[]; chart_history: number[]; chart_today: number[]; replies: Effect[];
  ladder: { booked: number | null; who: string | null; calls: number } | null;
}
export interface Answer { state: State; desk: Desk }
export interface Settings {
  broken_per_100: number; tight_pct: number; loose_pct: number; misread_pct: number; no_truck_pct: number;
  ask_room_pct: number; ladder_step: number; upkeep: number;
}
export type PartKey = "whole" | "rate_named" | "reason" | "day_check";
export interface Gain { gain: number; error: number }
export interface Part { key: PartKey; by_day: Gain[]; blend: Gain; upkeep: number; verdict: string; pays_from: number | null }
export interface Replay {
  parts: Part[]; results: { name: string; cost: number; covered: number }[][];
  honesty: { said: string; calls: number; came_true: number | null }[][]; calls: number;
}
export interface Booked { who: string; price: number }
