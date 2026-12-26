export type Table = "areas" | "changes" | "people" | "reviews" | "tests";
export type Tables = Record<Table, string>;
export type Kind = "person" | "agent" | "wait";

export interface Decision {
  id: string; title: string; area: string; author: string; agent: "pass" | "flag"; minutes: number;
  release: string; blocks: boolean; kind: Kind; person: string | null; why: string;
}
export interface AreaRow {
  name: string; repair_days: number; always: boolean; stories: number; defects: number; caught: number; missed: number; tested: number;
  defect_rate: number; miss_rate: number; hidden: number; days: number; word: boolean; needed: number | null;
}
export interface PersonRow { name: string; areas: string[]; hours: number; used: number }
export interface Way { out: number; wait: number; repair_days: number; pace?: number }
export interface Answer {
  decisions: Decision[]; areas: AreaRow[]; people: PersonRow[];
  ways: { everything: Way; trust: Way; plan: Way };
  need_hours: number; have_hours: number;
  catch: { full: [number, number]; quick: [number, number] };
  pace: { full: number; quick: number }; young: number; held: string[]; missing: Record<string, number> | null; fewest: boolean; searched: boolean; exact: boolean; versions: string[]; update: string;
}
export interface Sample { tables: Tables; today: string; version: string; next_version: string; limit: number; columns: Record<Table, string[]> }
export interface Fault { table: Table; line: number; text: string }

export interface Case {
  id: string; area: string; title: string; code: string; lines: number[]; planted: string; line: number; said: string;
  verdict: "caught" | "missed" | "wrong line" | "clean" | "false alarm";
}
export interface TestRun {
  by: "rules" | "model"; why: string; at: string;
  areas: Record<string, { caught: number; missed: number; false_alarms: number }>; cases: Case[];
}
export interface Desk { tables: Tables; today: string; version: string; limit: number; hours: Record<string, number>; own: boolean; run: TestRun | null }
