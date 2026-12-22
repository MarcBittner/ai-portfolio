import type { Play } from "./sdk/score";

export interface Summary {
  filmedSec: number;
  seenSec: number;
  lostSec: number;
  worstDelay: number;
  shareSec: [number, number, number];
}

export interface Segment {
  index: number;
  rung: number;
  lost: boolean;
  arrived: number;
}

export interface Clip {
  n: number;
  team: string;
  at: number;
  ready: boolean;
  settled: boolean;
  missingSec: number;
}

export interface Game {
  now: number;
  startMs: number;
  ended: boolean;
  network: string;
  fixed: boolean;
  level: "ok" | "warn" | "bad";
  headline: string;
  tell: string;
  summary: Summary;
  segments: Segment[];
  timeline: { at: number; text: string }[];
  plays: Play[];
  clips: Clip[];
}

export interface Comparison {
  adaptive: Summary;
  fixed: Summary;
  ladder: { name: string; mbps: number }[];
}

export async function request<T>(path: string, body?: unknown, method = body === undefined ? "GET" : "POST"): Promise<T> {
  const res = await fetch(path, { method, body: body === undefined ? undefined : JSON.stringify(body) });
  if (!res.ok) {
    const problem = await res.json().catch(() => ({}));
    throw Object.assign(new Error(problem.error ?? `request failed (${res.status})`), { status: res.status });
  }
  return res.status === 204 ? (undefined as T) : res.json();
}

export const clock = (sec: number) => `${Math.floor(sec / 60)}:${String(Math.floor(sec % 60)).padStart(2, "0")}`;
