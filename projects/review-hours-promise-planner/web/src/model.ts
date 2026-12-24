export const DAYS = 10;
export const DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "next Mon", "next Tue", "next Wed", "next Thu", "next Fri"];
/** Author time to add one missing piece of evidence. */
export const REWORK_MINUTES = 45;
/** Time an owner and a learner each spend before the learner may approve in that area. */
export const PAIR_MINUTES = 120;

export type Risk = "low" | "medium" | "high";
export type Evidence = "plan" | "tests" | "run";
export const EVIDENCE: Evidence[] = ["plan", "tests", "run"];
export const EVIDENCE_LABEL: Record<Evidence, string> = {
  plan: "a written plan", tests: "tests", run: "proof that it was run",
};

export interface Person { id: string; name: string; minutes: number; away: number[]; owns: string[] }
export interface Promised { id: string; name: string; due: number; must: boolean; kind: "roadmap" | "health" }
export interface Change {
  id: string; title: string; author: string; area: string; risk: Risk; lines: number;
  promise: string | null; ready: number; waited: number; missing: Evidence[];
}
export interface Repair { id: string; test: string; area: string; holder: string; minutes: number }
export interface Review { id: string; reviewer: string; change: string; area: string; risk: Risk; lines: number; minutes: number; escaped: boolean }
export type Bar = Record<Risk, number>;

export interface Plan {
  areas: string[]; people: Person[]; promises: Promised[]; changes: Change[];
  repairs: Repair[]; reviews: Review[]; bar: Bar;
}

export type Move =
  | { kind: "order" }
  | { kind: "back"; change: string }
  | { kind: "hand"; repair: string; to: string }
  | { kind: "pair"; area: string; learner: string; owner: string }
  | { kind: "stop"; change: string }
  | { kind: "hold"; promise: string };

export const moveKey = (m: Move): string => {
  switch (m.kind) {
    case "order": return "order";
    case "back": return `back:${m.change}`;
    case "hand": return `hand:${m.repair}:${m.to}`;
    case "pair": return `pair:${m.area}:${m.learner}`;
    case "stop": return `stop:${m.change}`;
    case "hold": return `hold:${m.promise}`;
  }
};

export const hours = (minutes: number): string => {
  const h = Math.round(minutes / 6) / 10;
  return `${h}\u00a0h`;
};
