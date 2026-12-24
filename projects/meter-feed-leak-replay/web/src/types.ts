export interface Meter {
  id: string; name: string; timezone: string; work_start: string; work_end: string;
  work_days: number[]; night_lpm: number; burst_lpm: number;
}
export interface Device { meter_id: string; serial: string; litres_per_pulse: number }
export interface Planned { meter_id: string; label: string; start: string; end: string; max_lpm: number }
export type Cause = "water" | "planned" | "gap" | "reset" | "spike" | "swap" | "other";
export interface Alarm {
  meter_id: string; kind: "burst" | "sustained"; start: number; at: number; end: number;
  start_local: string; at_local: string; end_local: string;
  litres: number; peak_lpm: number; estimated: boolean; cause: Cause; label?: string;
}
export interface Blind { meter_id: string; serial: string; since: number; since_local: string; rows: number }
export type Bucket = [number, boolean] | null;
export interface Result {
  meters: Meter[];
  start: number;
  bucket_seconds: number;
  production: Alarm[];
  rebuilt: {
    alarms: Alarm[];
    held_by_plan: Alarm[];
    blind: Blind[];
    quality: Record<string, number>;
    rejects: { line: number; reason: string }[];
  };
  series: Record<string, { production: Bucket[]; rebuilt: Bucket[] }>;
}
export interface Sample {
  meters: Meter[]; devices: Device[]; sustain_minutes: number;
  install_sheet: Device; site_note: { meter_id: string; text: string };
}
export interface SweepRow {
  minutes: number; caught: number; leaks: number; missed: string[];
  false_closures: number; false_at: string[]; litres_lost: number;
}
export interface Sweep { rows: SweepRow[]; recommended: number; current: number; blind: string[] }
export interface EvidenceRow {
  line: number; serial: string; ts: number; counter: number;
  production_litres: number | null; rebuilt_litres: number | null; fate: string;
}
