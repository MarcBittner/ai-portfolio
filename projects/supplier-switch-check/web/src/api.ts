import type { Detail, Explanation, LenderRule, Result, Value } from "../../server/exchange";
import type { Account, Fate, Rules } from "../../server/importers/types";
import type { CauseLine, Summary } from "../../server/report";
import type { Measured, RunEvent } from "../../server/runner";
import type { RunOptions } from "../../server/store";

export type { CauseLine, Detail, Explanation, LenderRule, Measured, Result, Rules, RunEvent, Summary, Value };

export interface Edit { kind: string; months: number; min_history_days: number }
export interface About {
  base: { suppliers: string; definitions: string }; lender_rule: LenderRule; draft_rules: Rules; most_own_bytes: number;
  definitions: Record<string, { note: string; hash: string; main: Edit; attributes: Record<string, { label: string; template: string; unit: string; window: string | null }> }>;
  causes: Record<string, { text: string; rule: keyof Rules | null }>;
}
export interface Run {
  id: string; state: "waiting" | "running" | "done" | "failed"; options: RunOptions; own_files: boolean; notes: string[]; shared: boolean;
  total: number; done: number; place: number; process: number | null; events: RunEvent[]; summary: Summary | null; measured: Measured | null; error: string | null;
}
export interface PersonLine {
  person: string; changed: Result["changed"]; answers: [string, string]; income: [Value, Value]; causes: string[]; answer_causes: string[]; moved: number;
}
interface FileSide { format: string; accounts: Account[]; not_used: Fate[] }
export interface OpenPerson { person: string; result: Result; result_hash: string; detail: Detail; files: { left: FileSide; right: FileSide } }
export interface Rebuilt { same: boolean; stored: Record<string, string>; rebuilt: Record<string, string> }
export interface Decision {
  decision: string; counts: { switch: number; stay: number }; importer: { version: string; rules: Rules; rules_hash: string };
  definition: { version: string; hash: string }; switch: { person: string; reason: string }[]; stay_with_current_supplier: { person: string; reason: string }[];
}

export class ApiError extends Error { constructor(readonly status: number, message: string) { super(message); } }

export async function call<T>(url: string, body?: unknown): Promise<T> {
  const r = await fetch(url, body === undefined ? undefined : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new ApiError(r.status, data.error ?? "The server did not answer as expected");
  return data as T;
}
