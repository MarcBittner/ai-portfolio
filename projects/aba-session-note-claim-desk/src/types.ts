export type Code = "97153" | "97155" | "97156" | "97151";
export type Mapped = Code | "NONE";
export type Cred = "RBT" | "BCBA";

export interface Segment { start: string; end: string; minutes: number; text: string }
export interface Client { id: string; name: string; authPeriod: string; limits: Record<Code, number>; used: Record<Code, number> }
export interface Scenario { id: string; title: string; story: string; clientId: string; provider: { name: string; cred: Cred }; date: string; note: string }

export type Source = "rules" | "model" | "staff" | "unresolved";
export interface Coded extends Segment { code: Mapped | null; source: Source; why: string; candidates?: Mapped[]; modelNote?: string }

export interface CodeTotal {
  code: Code; minutes: number; units: number; authorized: number; denied: number; amountCents: number; deniedCents: number; reason: string;
}
export interface Adjudication {
  segments: (Coded & { minutesBilled: number; note: string })[];
  totals: CodeTotal[]; authorizedUnits: number; deniedUnits: number; amountCents: number; deniedCents: number;
  overlaps: [number, number][]; unbilledMinutes: number;
}
