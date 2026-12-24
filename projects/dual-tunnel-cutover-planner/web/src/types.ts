export type Layer = "outer" | "inner";
export interface Device { name: string; site: string; layer: Layer; hub: boolean; config: string }
export interface Change { id: string; device: string; title: string; part: "add" | "retire" | null; text: string }
export interface SiteOptions { may_go_dark: boolean; console: boolean; nat: boolean }
export interface Settings {
  min_paths: number; window_start: string; window_hours: number; step_minutes: number;
  sites: Record<string, SiteOptions>;
}
export interface Run { done: string[]; failed: string[] }
export interface Package { devices: Device[]; changes: Change[]; settings: Settings; run?: Run | null }

export interface Segment { from: number; to: number; paths: number; leak: boolean; why: string; clock: string }
export interface Lane { site: string; segments: Segment[] }
export interface Paste { at: number; id: string; device: string; applied: boolean; clock: string }
export interface Finding {
  id: string; severity: "stop" | "warn"; title: string; detail: string; fix: string | null;
  lines: { change: string; device: string; line: string }[];
}
export interface Step {
  id: string; device: string; part: string | null; title: string; layer: Layer; clock: string; at: number;
  paths: Record<string, number>; dark: string[]; reduced: string[];
  paste: string[]; prove: string[]; keep: string[]; expect: string[]; back: string;
}
export interface Held { id: string; device: string; part: string | null; why: string }
export interface Side { outer: string; inner: string; room: number | null; ok: boolean }
export interface Analysis {
  verdict: { call: string; text: string };
  findings: Finding[];
  submitted: { pastes: Paste[]; lanes: Lane[]; end: number };
  window: number; window_end: string;
  sites: { site: string; full: number; need: number }[];
  devices: { name: string; vendor: string }[];
  plan: {
    status: "complete" | "partial" | "none" | "unproven"; steps: Step[]; held: Held[]; fits: number;
    explored: number; gap: string[]; bridged: boolean;
  };
  tunnels: { site: string; hub: string; before: Side; after: Side; mtu: number | null }[];
  notes: string[];
}
