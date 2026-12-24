export interface Delivery { kind: "page_views" | "ad_revenue"; csv: string; unit: "usd" | "cents" }
export interface Sample extends Delivery { title: string; ask: string; note: string }
export interface Start {
  today: string; days: string[]; weeks: string[]; habit: string[]; models: string[]; full_steps: number; samples: Sample[]; columns: Record<Delivery["kind"], string[]>;
}
export interface Step { model: string; day: string; why: string }
export interface FileCheck {
  held: boolean; findings: { code: string; hold: boolean; text: string }[]; set_aside: { line: number; code: string; text: string }[];
  repeated: number; rows: number; new: number; changed: number; known: number;
}
export interface Plan { check: FileCheck; steps: Step[] }
export interface Wrong { model: string; day: string; rows: number }
export interface Week { week: string; views: number[]; sessions: number[]; ad_revenue: number[]; signups: number[] }
export interface Article { week: string; title: string; views: number[]; ad_revenue: number[]; signups: number[] }
export interface Proof {
  plan: { steps: number; wrong_rows: number; wrong_days: Wrong[] }; habit: { steps: number; wrong_rows: number; wrong_days: Wrong[] }; full: { steps: number };
  revenue_gap: number; changes: { weeks: Week[]; articles: Article[] };
}
/** How far the current file has come. done counts finished steps. */
export type Stage = { at: "file" } | { at: "planned" } | { at: "crashed"; done: number; text: string } | { at: "built"; ran: number; skipped: number }
  | { at: "proved"; proof: Proof } | { at: "published"; steps: number; proof: Proof };
