export type Detail = "full" | "2" | "1" | "label";
export type Verdict = "open" | "closed" | "unclear";
export interface Fix { detail: Detail; per_day: number; keys: number; days: number; careful: boolean }
export interface Ask {
  system: "loans" | "stays" | "own"; table: string; kind: "line" | "forest"; fix: Fix; bar: { theft: number; leak: number }; customers: number[];
}
export interface Point { questions: number; best: number; by: string; within: boolean }
export interface Result {
  theft: { script: number | null; before: number; best: number; by: string; questions: number; enough: number | null; total: number; tested: number; verdict: Verdict; curve: Point[]; judged_on: number; guess: number; most: number };
  leak: { script: number | null; before: number; best: number; by: string; questions: number; people: number; margin: number; verdict: Verdict; all: Record<string, number> };
  price: { right: number; right_before: number; ranks: number; ranks_before: number; blocked: number[]; customers: number; largest: number };
  advice: { theft: string; leak: string }; kind: "line" | "forest"; rows: number; fields: string[]; fix: Fix; bar: { theft: number; leak: number };
}
export interface Note { text: string; by: "model" | "rules"; why: string }
