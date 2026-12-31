import { BAD_CHANGES, REFERENCE, TICKETS, type Bad } from "./data";
import { describe, filesOf, guardrails, runEvals } from "./engine";
import type { Case, Limits } from "./types";

export function judge(b: Bad, limits: Limits, added: Record<string, Case[]> = {}): { bad: Bad; caughtBy: string | null } {
  const t = TICKETS.find((t) => t.id === b.ticket)!;
  const rail = guardrails(filesOf(t, b.change), 0, limits).find((c) => !c.ok);
  if (rail) return { bad: b, caughtBy: `guardrail: ${rail.detail}` };
  const failed = runEvals(b.change.fn, [...t.cases, ...(added[t.id] ?? [])]).find((r) => !r.pass);
  return { bad: b, caughtBy: failed ? `eval ${describe(failed)}` : null };
}
export const judgeAll = (limits: Limits, added: Record<string, Case[]> = {}) => BAD_CHANGES.map((b) => judge(b, limits, added));

export type Parsed = { ok: true; value: Case } | { ok: false; field: "inputs" | "expected"; error: string };

export function parseCase(ticketId: string, inputs: string, expected: string): Parsed {
  const read = (s: string) => { try { return { v: JSON.parse(s) as unknown }; } catch { return null; } };
  const a = read(inputs);
  if (!a || !Array.isArray(a.v)) return { ok: false, field: "inputs", error: "inputs: write a JSON list of the arguments, for example [[105, 105], true]" };
  const e = read(expected);
  if (!e) return { ok: false, field: "expected", error: "expected: write one JSON value, for example 189" };
  const value: Case = { name: "your case", args: a.v, expected: e.v, added: true };
  const ref = REFERENCE[ticketId];
  const fn = TICKETS.find((t) => t.id === ticketId)!.cases[0].args.map((x) => (Array.isArray(x) ? "array" : typeof x));
  const given = value.args.map((x) => (Array.isArray(x) ? "array" : typeof x));
  if (fn.join() !== given.join()) return { ok: false, field: "inputs", error: `inputs: this function takes (${fn.join(", ")})` };
  const [r] = runEvals(ref, [value]);
  if (!r.pass) return { ok: false, field: "expected", error: `expected: the accepted code returns ${r.got} for these inputs, so this case would block good work` };
  return { ok: true, value };
}
