export type Files = Record<string, string>;
export type Decisions = Record<string, string>;
export type Verdict = "GO" | "HOLD" | "DECIDE" | "WAITS";

export interface Hop {
  device: string; kind: string; where: string; src: string; dst: string; permit: boolean; note: string; moved: string;
  rule: { line: number; text: string; broad: boolean; wave: number } | null;
}
export interface Trace {
  label: string; from: string; result: "permit" | "deny" | "lost" | "local"; src: string; dst: string; group: string; port: string;
  hops: Hop[]; note: string; why: string;
}
export interface Row {
  key: string; owner?: string; if_cut?: string; every?: string; part?: boolean; decision?: string; listed?: boolean;
  evidence: { kind: "seen" | "too short" | "unseen"; text: string; days: number[]; sessions: number };
  traces: Trace[];
}
export interface Check { name: string; ok: boolean; found: string[]; text: string }
export interface Wave {
  number: number; name: string; date: string; verdict: Verdict; reasons: string[]; stops: Row[]; strays: Row[]; works: Row[];
  checks: Check[]; rules_left: number; doors: Doors;
}
export interface Doors { tried: number; open: number; list: string[] }
export interface Result {
  log: { from: string; to: string; days: number; lines: number; names: string[] };
  waves: Wave[]; doors: Doors; down: { name: string; trace: Trace }[]; skipped: string[];
}
export interface Written { files: Files; added: { file: string; key: string; note: string; moved: boolean }[]; left: { key: string; why: string }[] }
export interface Part { device: string; kind: string; forward: string[]; back: string[]; notes: string[] }
export interface Script { wave: number; parts: Part[] }
