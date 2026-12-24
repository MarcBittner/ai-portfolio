export type Incident = "none" | "sdk" | "pause";
export interface Settings { caps: [number, number, number]; retest: number; incident: Incident; now: 20 | 40 | 60; buyer: 0 | 1 | 2 }
export interface Row {
  label: string; offered: number; learner: number; aware: number; bidRate: number; value: number; missing: number; reason: string;
}
export interface Diagnosis {
  id: number; format: number; label: string; cause: "signal" | "demand" | "blind"; text: string; weight: number;
}
export interface Buyer { name: string; buys: string; cap: number; offered: number; cut: number; rows: Row[]; diagnosis: Diagnosis[] }
export interface Replay {
  minutes: number; policies: { name: string; revenue: number[] }[]; buyers: Buyer[]; gate: { code: string; share: number }[]; held: number; decided: number;
}
export interface Advice { shares: number[]; revenue: number[][]; best: number }
export interface Finding { code: string; path: string; action: "hold" | "repair" | "note"; owner: string; text: string }
export interface Decision { buyer: string; refused: string; chance: number; value: number; cut: number; missing: boolean; known: boolean; guess: boolean }
export interface Check { hold: boolean; findings: Finding[]; outgoing: unknown; segment: string; buyers: Decision[]; app: string; appAds: string }
export interface Sample { title: string; body: string }
