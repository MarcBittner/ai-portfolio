export type State = "clean" | "confirm" | "rekey" | "edit" | "rewrite" | "new";
export interface Finding { code: string; text: string; fix: "edit" | "writer" | "key" | "note" }
export interface Item {
  id: string; domain: string; level: string; ref: string; stem: string; options: string[]; key: string; text: string; state: State;
  counts_as: string; notes: string[]; findings: Finding[]; brief: string;
  worked: { title: string; missing: string[]; sure: boolean; values: [string, number | number[] | null][]; right: { value: string; name: string }[] } | null;
}
export interface Job { id: string; state: State; minutes: number; domain: string; level: string; by: number; fits: boolean }
export interface Plan {
  size: number; ready: number; minutes: number; limit: number; reachable: boolean; work: Job[]; picked: string[]; new: number;
  keys: Record<string, number>; short: string[];
  domains: { name: string; need: number; ready: number; pool: number }[]; levels: { name: string; need: number; have: number }[]; strays: string[];
}
export interface Result { items: Item[]; pairs: { a: string; b: string; why: string }[]; plan: Plan }
export interface Draft { item: Item; by: "model" | "rules"; label: string; did: string[]; why: string; changed: boolean }
export type Counts = Record<string, number>;
export interface ExamSet { id: string; name: string; text: string; terms: string; hours: number; need: Counts; least: Counts }
export interface Sample { sets: ExamSet[]; minutes: Counts; levels: string[]; model: boolean }
export interface Desk {
  id: string; text: string; terms: string; hours: number; need: Counts; least: Counts; minutes: Counts; confirmed: Record<string, string>; out: string[];
  open: string;
}
