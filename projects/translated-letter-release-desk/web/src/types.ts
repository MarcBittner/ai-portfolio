export type Stakes = "rights" | "action" | "information";
export interface Stream {
  id: string; partner: string; letter: string; language: string; stakes: Stakes;
  /** Letters a week. */
  volume: number;
  /** Minutes to read one AI draft, and to translate one letter by hand. */
  readMin: number; handMin: number;
  /** Share of letters without free text, in percent, and the hours to translate that fixed text once. */
  fixed: number; templateHours: number;
  /** The model and instructions in use now. */
  version: string;
  /** Letters that went out unread on this version. */
  unread: number;
}
export interface Read {
  stream: string; date: string; version: string; reviewer: string; qualified: boolean; letters: number; serious: number; note: string;
}
/** An error that reached a resident. It stays open until the letters are re-read and a fix is recorded. */
export interface Incident { stream: string; what: string; version: string; toReread: number; found: number | null }
export type Template = "planned" | "ready";
export interface Settings { limits: Record<Exclude<Stakes, "rights">, number>; stop: number; hours: Record<string, number> }
export type Verdict = "stopped" | "hand" | "read" | "spot";
export interface Evidence { counted: number; serious: number; oldVersion: number; unqualified: number; worst: number; best: number }
export interface Decision {
  stream: Stream; verdict: Verdict; reason: string; evidence: Evidence;
  /** Clean letters still to read before a spot check is enough. Null when no number of reads can do it. */
  missing: number | null; sample: number;
}
