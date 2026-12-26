export interface Doc { id: string; name: string; text: string }
export type Value = string | number;
export interface Claim { field: string; value: Value; doc: string; quote: string }
export interface Case { id: string; docs: Doc[]; claims: Claim[]; read_by: string; dropped: string[]; sent_to_model: string;
  approver: string; approved: string; fault: string; log: string[]; ledger: { step: string }[];
  systems: { deal: Record<string, Value | null>; deal_version: number; projects: Record<string, unknown>[];
    subscriptions: Record<string, unknown>[]; drafts: Record<string, unknown>[] } }
export interface Option { value: Value; label?: string; doc: string; from: string; quote: string }
export interface Question { id: string; label: string; why: string; options: Option[]; contract: Value | null }
export interface Step { id: string; title: string; system: string; payload: Record<string, unknown>; note: string; key: string;
  tries: number; state: "waiting" | "sent" | "unknown" | "done" | "refused" }
export interface View { stage: "read" | "decide" | "approve" | "run" | "check" | "done"; questions: Question[]; steps: Step[]; code: string;
  facts: { id: string; label: string; value: Value | null; open: boolean; picked: boolean; from: string; quote: string }[];
  promises: { value: string; state: string; covers: string; quote: string; from: string }[]; left: Record<string, number>;
  plain: Record<string, number>; faults: Record<string, string>; model: boolean; changed: boolean; billing: string }
export interface Answer { case: Case; view: View }
