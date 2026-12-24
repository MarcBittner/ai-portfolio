export type Answer = "yes" | "no" | "unclear";
export interface Case { id: string; text: string; current: "yes" | "no"; candidate: "yes" | "no"; answer: Answer | null; sample_answer: Answer | null }
export interface Question { id: string; name: string; ask: string; rule: string; harmful: "yes" | "no"; words: string[]; charts: number; cases: Case[] }
export interface Settings {
  limit: number; sureness: 90 | 95 | 99; limit_moved: boolean; volume: number; current_price: number; candidate_price: number;
  current_seconds: number; candidate_seconds: number; minutes: number;
}
export interface Desk { questions: Question[]; settings: Settings }
export type Verdict = "switch" | "keep" | "open" | null;
export interface Look {
  id: string; verdict: Verdict; harm_new: number; harm_old: number; read: number; unread: number; unclear: number; disagreements: number;
  next: string | null; needed: number | null; why: string; extra_hours: [number, number];
  words: { word: string; misses: number; of_misses: number; others: number; of_others: number }[];
}
export interface Review {
  questions: Look[]; charts: number; answers: number; disagreements: number; read: number; routes: Record<string, string>;
  saves: number; could_save: number; memo: string; test_set: string;
}
export interface Marks { by: "model" | "words"; spans: [number, number][]; dropped: number; why: string }
