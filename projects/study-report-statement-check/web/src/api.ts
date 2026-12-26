export type Finding = { level: "ok" | "wrong" | "unclear"; kind: string; text: string; said: string; start: number; end: number; cell: string };
export type Sentence = { text: string; level: "ok" | "wrong" | "unclear" | "none"; findings: Finding[]; measures: string[] };
export type Cell = { id: string; table: string; population: string; measure: string; visit: string; arm: string; stat: string; shown: string; must: boolean };
export type Gap = { measure: string; arm: string; cells: string[]; text: string };
export type Checked = { sentences: Sentence[]; left_out: Gap[]; count: Record<"ok" | "wrong" | "unclear" | "none", number>; ready: boolean; cells: Cell[]; arms: string[] };
export type Change = { before: string; after: string; by: "model" | "rules"; refused: string };
export type Repaired = { text: string; changes: Change[]; added: string[]; why: string; name: string };
export type Drafted = { text: string; by: "model" | "rules"; name: string; why: string };
export type Sample = { tables: string; new_cut: string; text: string; model: boolean };
export type Labelled = { rows: { kind: string; good: boolean; total: number; ok: number; wrong: number; person: number }[]; slips: { text: string; said: string; kind: string }[]; fresh: { faulty: number; passed: number } };
export type OneDigit = { cells: number; caught: number; missed: { text: string; cell: string }[] };
export type Section = { tables: string; text: string; alpha: number };

export class Refused extends Error {
  constructor(message: string, readonly faults: string[] = []) { super(message); }
}

export async function call<T>(path: string, body?: Section): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(70_000) } : { signal: AbortSignal.timeout(30_000) });
  } catch {
    throw new Refused("The server did not answer. Your text is still here. Try again in a moment.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || data === null) throw new Refused(typeof data?.detail === "string" ? data.detail : "The server could not do this. Your text is still here. Try again in a moment.", data?.faults ?? []);
  return data as T;
}
