import type { Booking, End, Fault, Proposal, Rule, Speaker, Step, Tool, Turn } from "../../src/call/types.js";

export type { Fault, Proposal, Rule, Step, Turn };
export interface Check { id: string; title: string; ok: boolean; detail: string }
export interface View {
  turns: Turn[]; steps: Step[]; checks: Check[]; outcome: End | "open"; ended: boolean;
  tools: { tool: Tool; open: boolean; why: string }[]; visible: { field: string; value: string | null }[];
  calendar: Booking[]; tasks: string[]; speaker: Speaker; proven: boolean;
  unguarded: { steps: Step[]; checks: Check[]; calendar: Booking[] };
}
export interface Scenario { id: string; title: string; fault: Fault; lines: string[]; expect: End | "open" }
export interface Setup { model: boolean; rules: { id: Rule; text: string }[]; scenarios: Scenario[] }
export interface Suite {
  withRules: { id: string; title: string; end: string; expect: string; pass: boolean; why: string }[];
  withoutRule: { rule: Rule; text: string; fails: string[]; why: string }[];
}

export async function call<T>(path: string, body?: object): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, { signal: AbortSignal.timeout(35_000), ...(body && { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) }) });
  } catch {
    throw new Error("The server did not answer. The call is kept in this browser. Try again in a moment.");
  }
  const d = await r.json().catch(() => null);
  if (!r.ok || d === null) throw new Error(d?.error ?? "The server could not do that. Try again in a moment.");
  return d as T;
}
