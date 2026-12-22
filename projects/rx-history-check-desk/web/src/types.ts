export type Level = "high" | "review" | "clear";
export type Status = "waiting" | "released" | "held";

export interface QueueItem {
  id: number; patient: string; drug: string; strength_mg: number; status: Status; check: Level; findings: number;
}
export interface Fill {
  id: number; drug: string; strength_mg: number; quantity: number; days_supply: number; filled: string;
  prescriber: string; pharmacy: string; source: string;
}
export interface Finding { code: string; level: "high" | "review"; text: string; fills: number[] }
export interface Detail {
  rx: { id: number; patient: string; born: string; drug: string; strength_mg: number; quantity: number;
        days_supply: number; prescriber: string; status: Status };
  fills: Fill[];
  audit: { at: string; action: string; detail: string }[];
  check: { status: Level; mme: number; findings: Finding[] };
}
export interface Sentence { text: string; cites: string[]; ok: boolean; problem: string | null }
export interface Draft { source: string; sent: unknown; sentences: Sentence[] }
