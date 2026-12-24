export type Files = Record<string, string>;
export type State = "OK" | "MISSING" | "OLD" | "WRONG";
export type Rules = { count: string; id: string; day: string; order: string; sites: Record<string, string> };
export type Pick = { person: string; item: string };
export type Desk = { files: Files; rules: Rules; done: string[]; pick: Pick | null; own?: boolean };
export type Totals = { expected: number; missing: number; old: number; wrong: number; people: number };
export type Fault = { key: string; code?: string; stop: string; chosen: string; gaps: number; wrong: number; options: { value: string; gaps: number; wrong: number }[]; evidence: string[] };
export type Row = { id: string; day: string; site?: string; what: string; value: string; limit: string; over: boolean; now?: State; after?: State; held?: string };
export type Person = { label: string; masked: string; stays: { site: string; from: string; to: string }[]; rows: Row[] };
export type Report = {
  before: Totals; now: Totals; after: Totals; stops: { key: string; in: number; lost: number }[]; faults: Fault[]; people: Person[];
  replay: { message: string; items: number; changes: number; parts: number }[]; done: string[]; hops?: { stop: string; text: string; ok: boolean }[]; warnings: string[]; note: string;
};
export type Replayed = { done: string[]; messages: number; changed: number; skipped: number; stopped: boolean };

export const TODAY: Rules = { count: "TAKE", id: "NUMBER", day: "UTC", order: "ARRIVAL", sites: {} };

export class Problem extends Error {
  constructor(message: string, readonly file?: string, readonly line?: number, readonly refused = false) {
    super(message);
  }
}

export const MAX_BYTES = 1_500_000;

async function call<T>(path: string, body?: unknown): Promise<T> {
  let answer: Response;
  const text = body === undefined ? "" : JSON.stringify(body);
  // The server stops reading here too, but a browser that is still sending would see only a lost connection.
  if (new Blob([text]).size > MAX_BYTES) throw new Problem("The files are too large. All five together may have 1.5 MB.", undefined, undefined, true);
  try {
    answer = await fetch(path, { signal: AbortSignal.timeout(40_000), ...(text && { method: "POST", headers: { "Content-Type": "application/json" }, body: text }) });
  } catch {
    throw new Problem("The server did not answer. Nothing was changed. Try again.");
  }
  const data = await answer.json().catch(() => null);
  if (!answer.ok || data === null) throw new Problem(data?.message ?? `The server answered ${answer.status}. Nothing was changed. Try again.`, data?.file, data?.line, answer.status < 429);
  return data as T;
}

export const sample = () => call<Files>("/api/sample");
export const trace = (desk: Desk) => call<Report>("/api/trace", desk);
export const replay = (desk: Desk, how: { stop?: boolean; again?: boolean }) => call<Replayed>("/api/replay", { ...desk, ...how });
