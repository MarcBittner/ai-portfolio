export interface Fact { line: number; asset: string; state: "down" | "up" | "closed" | "open"; until: string | null; quote: string }
export interface OpenLine { line: number; at: string; text: string; assets: string[] }
export interface Judged { ore: number; waste: number; clay: number; faults: string[]; waits: string[]; timeline: { from: string; to: string; roads: Record<string, string>; ore_rate: number; clay: number }[] }
export interface Move { truck: string; from: string; to: string }
export interface Plan extends Judged { assign: Record<string, string>; moves: Move[]; needs: Role; by_choice: boolean }
export interface Rule { value: number; doc: string; revision: number; quote: string; passed_over: { doc: string; revision: number; value: number }[] }
export type Role = "dispatcher" | "supervisor";
export interface Result {
  from: string; to: string; by: string; dropped: string[]; facts: Fact[]; open_lines: OpenLine[]; notes: string[]; out: string[];
  closures: { road: string; from: string; to: string; why: string }[]; rules: Record<string, Rule>;
  alternatives: (Judged & { name: string })[]; plan: Plan | null;
}
export interface Step { number: number; key: string; state: "ok" | "warn" | "failed"; title: string; note: string; ms: number; attempt: number }
export interface Run {
  id: number; status: "running" | "stopped" | "done" | "failed"; fault: string; error: string | null; steps: Step[]; lines: number; result: Result | null;
  sent: { at: string; role: Role; moves: Move[] } | null;
}
export interface Visit { visit: string; now: string; positions: Record<string, string>; lines: { number: number; at: string; text: string }[]; run: Run | null }
export interface Site { faults: { id: string; name: string }[]; model: boolean; crusher: number; shovels: { id: string; material: string; clay: number; rate: number; routes: [string, number][] }[]; trucks: Record<string, number> }
export interface Evals { by: string; ms: number; dropped: number; totals: Record<Grade, number>; rows: { text: string; expected: [string, string, string | null][]; got: [string, string, string | null][]; grade: Grade }[] }
export type Grade = "right" | "asked" | "wrong";

export class Gone extends Error {}

export async function ask<T>(path: string, visit = "", body?: object): Promise<T> {
  let answer: Response;
  try {
    answer = await fetch(`/api/${path}`, { headers: { "x-visit": visit, "Content-Type": "application/json" }, ...(body && { method: "POST", body: JSON.stringify(body) }) });
  } catch {
    throw new Error("The server does not answer. Try again in a moment.");
  }
  const data = await answer.json().catch(() => ({}));
  if (answer.ok) return data as T;
  const reason = typeof data.detail === "string" ? data.detail : "The server refused this.";
  throw answer.status === 404 && path === "visit" ? new Gone(reason) : new Error(reason);
}
