export type Table = "kinds" | "log";
export type Tables = Record<Table, string>;
export interface Pick { design: string | null; threshold: number }
export interface Sign { right: number; alone: number }
export interface Summary { right: number | null; floor: number | null; alone: number; miss: number; saving: number; credit: number; sign: Sign | null; holds: boolean }
export interface KindRow {
  name: string; monthly: number; share: number; pilot_share: number; cases: number; measured: number; to_prove: number; draft_right: number; draft_cases: number;
}
export interface PlanRow extends Pick { name: string; right: number; alone: number; measured: number; forced: boolean }
export interface Answer {
  draft: Summary & { design: string; pilot_right: number; cases: number; mix_right: number | null };
  designs: { name: string; right: number }[];
  kinds: KindRow[];
  plan: (Summary & { kinds: PlanRow[]; by_hand: boolean }) | null;
  single: (Summary & Pick) | null;
  more: { name: string; floor: number; goal: number; needed: number | null }[];
  highest: number | null;
  /** Some plan clears the bar, but none of them saves the client money. */
  unpaid: boolean;
}
export interface Settings { client: string; bar: number; person_hour: number; credit: number; draft_design: string }
export interface Sample extends Settings { tables: Tables; columns: Record<Table, string[]> }
export interface Desk extends Settings { tables: Tables; /** The rate the draft promises, before the reader tries others. */ promise: number; forced: string[]; plan: Record<string, Pick> | null; stage: "draft" | "plan"; own: boolean }
export interface Fault { table: Table; line: number; text: string }
export interface Check { rule: string; says: string; ok: boolean; fault: string }
export interface Clause { text: string; by: "rules" | "model"; why: string; checks: Check[] }
export interface Facts { client: string; right: number; alone: number; by_system: string[]; by_people: string[] }
