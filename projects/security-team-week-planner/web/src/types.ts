export type Skill = "appsec" | "cloud" | "infra" | "payments" | "ai";
export type Kind = "review" | "finding" | "project";
export type GiveKind = "pause" | "late_answer" | "light" | "vendor" | "move_launch" | "extend_fix";

export interface Person { name: string; skills: Skill[]; days_per_week: number; off?: string[] }

export interface Item {
  id: string; kind: Kind; title: string; owner: string; needs: Skill[]; days: number;
  data?: "card" | "identity" | "customer" | "none"; arrived: string;
  severity?: "critical" | "high" | "medium" | "low" | null;
  exposure?: "internet" | "partner" | "internal" | null;
  exploited?: boolean; eng_days?: number;
  launch?: string | null; buffer_days?: number; launch_fixed?: boolean; ai_acts?: boolean;
  due?: string | null; audit?: string;
}

export interface Rates { late_answer: number; light: number; vendor_day: number; launch_week: number; fix_week: number }
export interface Policy {
  review_sla: number; light_days: number; fix_days: number[]; vendor_days: number;
  vendor_start: string | null; vendor_rate: number; rates: Rates;
}
export interface Setup {
  start: string; weeks: number; holidays: string[]; people: Person[]; items: Item[]; policy: Partial<Policy>;
}
export interface Answer { item: string; give: GiveKind; answer: "agreed" | "refused"; weeks: number }

export interface Give {
  item: string; give: GiveKind; weeks: number; cost: number; to: string; title: string; agreed: boolean;
  what: string; after_promise: string | null; if_no_steps: string[]; if_no_price: string; note: string;
}
export interface RuledOut { give: GiveKind; way: string; why: string; kind: "red_line" | "refused" | "no_help" }
export interface Breach { item: string; title: string; to: string; what: string; note: string; ruled_out: RuledOut[] }
export interface Late { item: string; title: string; to: string; what: string; why: string; note: string }
export interface ItemFacts {
  item: string; later: boolean; due: string; promise: string | null; level: number | null; why: string[];
  note: string | null; fix_due: string | null; able: string[]; red_lines: { give: GiveKind; why: string }[];
}
export interface Plan {
  fits: boolean; nobody: string[]; proven: boolean; cost: number; ends: string; record: string; pinch_text: string | null;
  pinch: null | { people: string[]; items: string[]; needed: number; available: number; short: number; by: string };
  gives: Give[]; breaches: Breach[]; already_late: Late[]; as_they_come: string[]; late_answers: string[];
  done: { item: string; person: string | null; give: string; finish: string | null; lands: string | null }[];
  days: { item: string; person: string; date: string; days: number }[];
  vendor: { days: number; money: number; budget: number };
  weeks: { monday: string; holidays: number }[];
  load: { person: string; available: number; booked: number }[];
  split: Record<"asked" | "planned", Record<Kind, number>>;
  items: ItemFacts[]; stale_answers: Answer[];
}
export interface HireOption {
  like: string; skills: Skill[]; cost: number; saved: number; misses: number; proven: boolean;
  no_longer_needed: { item: string; give: GiveKind; title: string }[];
  needed_instead: { item: string; give: GiveKind; title: string }[];
}
export interface Imported { items: Item[]; rejected: { row: number; why: string }[] }
