export type Route = "error" | "info" | "hardship" | "general";
export type Filed = Route | "person";
export interface Sheet {
  definitions: Record<Route, string>;
  cues: Record<Route, string[]>;
  unmatched_to_person: boolean;
  two_routes_to_person: boolean;
}
export interface Letter {
  id: string; set: "practice" | "held" | "reserve"; received: string; truth: Route; clock: string;
  text: string; words: string; why: string;
}
export interface Answer { id: string; route: Filed; quote: string; note: string }
export interface Reading { answers: Answer[]; by: "rules" | "model" | "paste"; label: string; notice: string }
export interface Tally { n: number; clock: number; right: number; missed: number; wrong_desk: number; false_alarm: number; person: number }
export interface Mode { mode: "shadow" | "sampling" | "hands_off"; hours: number; cost: number; missed: number; missed_worst: number; net: number; net_worst: number }
export type Status = "not_yet" | "shadow" | "release" | "not_worth" | "cannot";
export interface Result {
  practice: Tally; held: Tally; upper: number; need_total: number; need_more: number; need_days: number | null;
  modes: Mode[]; today: { hours: number; cost: number }; gate: { status: Status; why: string };
}
export type Inputs = Record<string, number>;
export interface Entry { what: string; practice: string; held: string; person: string; net: string; verdict: string }
export interface Deadline { what: string; days: number; rule: string; due: string }
