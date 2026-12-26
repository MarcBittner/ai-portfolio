export type Day = "Mon" | "Tue" | "Wed" | "Thu" | "Fri" | "Sat";
export type Kind = "directive" | "audit" | "own" | "none";
export interface Job { id: string; name: string; system: string; hours: number; skill: string; where: "desk" | "window"; due: Day | "later"; kind: Kind }
export interface Person { name: string; can: string[]; hours: number[]; windows: number; away: Day[] }
export interface Win { day: Day; hours: number; systems: string[] }
export interface Week { jobs: Job[]; people: Person[]; windows: Win[]; reserve: number }
export interface Place { person: string; block: string }
export type Event =
  | { type: "away"; person: string; until: string }
  | { type: "failed"; job: string; hours: number }
  | { type: "pulled"; job: string; due: string };
export interface Step { type: string; person?: string; skill?: string; day?: string; system?: string }
export interface Tried { step: Step; title: string; price: string; helps: boolean; saves: string[]; loses: string[]; proven: boolean }
export interface Missed { id: string; why: { slot: string; person: string; text: string }[]; ask_by: Day; too_late: boolean; request: string }
export interface Answer {
  week: Week; before: Record<string, Place>; places: Record<string, Place>; moved: string[]; proven: boolean;
  dated: number; kept: number; missed: Missed[]; tried: Tried[]; untried: number; room: Record<string, Record<string, number>>;
}
export interface Sample { jobs: string; people: string; windows: string; week: Week; events: { id: string; label: string; events: Event[] }[] }
export interface Taken { step: Step; title: string }
export interface State { week: Week | null; tables: [string, string, string] | null; events: Event[]; steps: Taken[]; reserve: number; notice: number }
