export type Stage = "Waiting on client" | "In progress" | "In review" | "Complete";

export interface Task { id: number; title: string; estimate_hours: number; needs_documents: boolean; done: boolean }
export interface DocumentRequest { id: number; name: string; requested: string; received: string | null }
export interface Engagement {
  id: number; client: string; contact: string; service: string; due: string; owner: string; owner_id: number;
  stage: Stage; risk: "ok" | "at-risk" | "overdue"; reason: string; unbilled: number; hours_logged: number;
  tasks: Task[]; documents: DocumentRequest[];
}
export interface Staff { id: number; name: string; weekly_hours: number; open_hours: number }
export interface Board {
  engagements: Engagement[]; staff: Staff[];
  totals: { open: number; waiting: number; at_risk: number; unbilled: number };
}
export interface Draft { text: string; source: string; checked: string }
