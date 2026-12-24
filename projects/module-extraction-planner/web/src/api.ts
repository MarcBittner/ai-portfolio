export type Verdict = "next" | "can" | "unsafe" | "no_room" | "gap" | "leave";
export type Design = "call" | "retry" | "outbox" | "reserve";
export type State = "whole" | "nothing" | "half" | "twice" | "stale" | "stuck";

export interface Run { failure: string; state: State; local: number[]; remote: number[]; steps: string[] }
export interface Work {
  kind: "shared" | "command" | "join" | "batch" | "read";
  weeks: number; seen: number; entry: string; caller: string; caller_moves: boolean;
  tables: string[]; local: string[]; remote: string[];
  decision: boolean; repeatable: boolean; design: Design; best_design: Design; safe: boolean;
  per_request: number; lines: { sql: string; moves: boolean }[]; shape?: string;
}
export interface Module {
  name: string; owner: string; verdict: Verdict; reason: string; weeks: number; at_least: boolean;
  lost_days: number; saves_per_quarter: number; first_year: number;
  fit: { fits: boolean; finish: number | null; slips: Record<string, number>; finishes: Record<string, number | null> };
  boundary: { work: Work[]; gaps: { kind: string; name: string }[] };
  gap_notes: string[]; contracts: Record<string, string>; note: string;
}
export interface RoadmapRow { name: string; weeks: number; people: number; due: number; fixed: boolean; finish: number | null }
export interface Report {
  next: string | null; modules: Module[]; roadmap: RoadmapRow[]; unowned: string[]; warnings: string[];
  drills: Record<string, Record<Design, Run[]>>;
  starts_on: string; horizon: number; engineers: number; focus: number; rates: Record<string, number>;
  evidence: { statements: number; transactions: number; first: string; last: string };
}
export interface Input { log: string; plan: string }
export interface Choices {
  designs: Record<string, Design>; owners: Record<string, string>; fixed: Record<string, boolean>; engineers: number | null;
}
export const NO_CHOICES: Choices = { designs: {}, owners: {}, fixed: {}, engineers: null };

export class Refused extends Error {
  constructor(readonly where: string, message: string) { super(message); }
}

async function body(r: Response) {
  const data = await r.json().catch(() => null);
  if (r.ok && data) return data;
  const detail = Array.isArray(data?.detail) ? data.detail[0]?.msg : null;
  throw new Refused(data?.where ?? "server", data?.message ?? detail ?? `The server answered ${r.status}. Try again.`);
}

const reach = (url: string, init?: RequestInit) =>
  fetch(url, init).catch(() => { throw new Refused("server", "The server cannot be reached. Try again."); });

export const getSample = async (): Promise<Input> => body(await reach("/api/sample"));
export const analyse = async (input: Input, choices: Choices): Promise<Report> =>
  body(await reach("/api/analyse", {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ ...input, choices }),
  }));
