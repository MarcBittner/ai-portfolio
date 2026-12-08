export type Code =
  | "EXAM" | "VAX_RABIES" | "VAX_DHPP" | "VAX_FVRCP" | "VAX_BORD" | "FECAL" | "HW_TEST" | "DENTAL" | "MICROCHIP" | "BLOOD_SENIOR";
export type Mapped = Code | "NONE";

export interface Benefit { code: Code; name: string; listCents: number; allowanceCents: number }
export interface PlanBenefit { code: Code; limit: number }
export interface Plan { id: string; name: string; monthlyCents: number; discountPct: number; benefits: PlanBenefit[] }
export type Standing = "active" | "past_due";
export interface Member { id: string; pet: string; species: "dog" | "cat"; planId: string; standing: Standing; daysPastDue: number; used: Partial<Record<Code, number>> }
export interface Line { text: string; qty: number; unitCents: number }
export interface Scenario { id: string; title: string; story: string; memberId: string; lines: Line[] }

export type Source = "rules" | "model" | "staff" | "unresolved";
export interface Classified extends Line { code: Mapped | null; source: Source; why: string; candidates?: Mapped[]; modelNote?: string }

export type Treatment = "plan" | "plan+discount" | "discount" | "full";
export interface Priced extends Classified {
  grossCents: number; planCents: number; discountCents: number; memberCents: number; treatment: Treatment; reason: string;
}
export interface Adjudication {
  lines: Priced[]; grossCents: number; planCents: number; discountCents: number; memberCents: number;
  coverage: "in_force" | "grace" | "paused"; consumed: Partial<Record<Code, number>>;
}
