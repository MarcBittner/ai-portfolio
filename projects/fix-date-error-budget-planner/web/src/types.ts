export type Rank = "exploited" | "high" | "moderate" | "low" | "promised" | "reliability";
export interface Client { id: string; name: string; slo: number; reserve_pct: number; planned_counts: boolean;
  window_days: number[]; extra_days: number[]; notice_days: number; freeze_from: string | null; freeze_to: string | null }
export interface Engineer { id: string; name: string; hours: number[]; access: string[] }
export interface Change { id: string; client: string; title: string; rank: Rank; date: string | null; downtime: number;
  hours: number; shares_restart: boolean; prevents: number }
export interface Incident { client: string; date: string; minutes: number; note: string }
export interface Week { start: string; clients: Client[]; engineers: Engineer[]; changes: Change[]; incidents: Incident[];
  days: Record<string, number>; points: Record<string, number> }
export type State = "planned" | "late" | "missed" | "can wait";
export interface Row { id: string; client: string; title: string; rank: Rank; state: State; day: number | null;
  engineer: string | null; downtime: number; hours: number; due_label: string | null; due_index: number | null;
  day_label: string | null; days: { label: string; why: string; text: string }[]; points: number }
export interface Plan { days: string[]; changes: Row[]; proven: boolean; broken: string[]; points: number;
  in_scope: number; off_date: number;
  clients: { id: string; name: string; slo: number; allowance: number; spent: number; reserve: number; counts: boolean;
    days: { closed: string; planned: number; left: number }[] }[];
  people: { id: string; name: string; hours: number[]; used: number[] }[];
  notes: { client: string; name: string; off_date: number; text: string }[] }
export interface Option { label: string; who: "client" | "you"; helps: boolean; hurts: string[]; effect: string; week?: Week }
export interface Options { id: string; options: Option[]; passed?: boolean; cut?: boolean; none?: boolean }
