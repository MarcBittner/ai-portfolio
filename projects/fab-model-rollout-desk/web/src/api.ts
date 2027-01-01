export type Decision = 'on' | 'silent' | 'hold';
export interface Check { id: string; name: string; ok: boolean; short: string; text: string }
export interface Verdict { decision: Decision; label: string; means: string; checks: Check[]; blockers: string[] }
export interface Fab {
  id: string; name: string; hz: number; version: string; lab: boolean; promised: boolean; max: number;
  now: Verdict; after: Verdict;
}
export interface Item { id: string; label: string; eng: number; ds: number; ticked: boolean; planned: boolean }
export interface LeftOut { fab: string; name: string; promised: boolean; why: string; possible: boolean }
export interface Board {
  fabs: Fab[]; items: Item[]; used: { eng: number; ds: number }; over: boolean;
  plan: { work: string[]; labels: string[]; eng: number; ds: number; on: string[]; silent: string[]; left_out: LeftOut[] };
  one_more: { days: string; names: string[] } | null;
  claim: { fab: string; caught: number; bad: number; false: number; good: number };
  counted: { judged: number; setup: number; in_lot: number };
}
export interface Option {
  work: string[]; label: string; eng: number; ds: number; decision: Decision; means: string;
  cells: Record<string, string>; ticked: boolean;
}
export interface WaferTrace {
  label: string; bad: boolean; fault: string | null; notebook: number; product: number; today: boolean; kept: boolean;
  sensor: number; differ: boolean; t: number[]; values: number[][]; notebook_window: [number, number];
  product_window: [number, number]; readings: { notebook: number; product: number };
  means: { notebook: number[]; product: number[] };
}
export interface Score { wafer: string; bad: boolean; score: number; alarm: boolean }
export interface Detail extends Verdict {
  id: string; name: string; hz: number; limit: number; options: Option[]; wafer: WaferTrace; scores: Score[];
  code: { notebook: string; product: string };
}
export interface Note { text: string; by: 'rules' | 'model'; line: string }
export interface OwnResult extends Verdict {
  look: { lot: string; wafer: string; notebook: number; product: number; why: string }[]; more: number; skipped: number;
}

/** Throws an Error whose message can be shown to the reader. */
export async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? {} : {
      method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body),
    });
  } catch {
    throw new Error('The server did not answer. Check the connection and press Try again.');
  }
  const data = await r.json().catch(() => null);
  if (r.ok && data) return data as T;
  const detail = data?.detail;
  throw new Error(typeof detail === 'string' ? detail : 'The server could not do this. Press Try again.');
}
