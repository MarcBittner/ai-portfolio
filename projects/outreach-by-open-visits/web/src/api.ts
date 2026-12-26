export const TABLES = ["customers", "visits", "history"] as const;
export type Table = (typeof TABLES)[number];
export type Texts = Record<Table, string>;
export interface Rules { limit_percent: number; keep: Record<string, number>; order: string[]; gap_days: number }
export interface Step { kind: string; id?: string; visit?: string; text?: string; result?: string; ids?: string[] }
export interface State extends Texts { rules: Rules; log: Step[] }

export interface Forecast { too_many: number; yes: number; turned_away: number; empty: number }
export interface Trade {
  trade: string; due: number; wave: number; fill: number; short: number; line: number; keep: number; now: Forecast; next: number | null; all: Forecast;
  curve: [number, number][]; shares: { reason: string; texts: number; yes: number; share: number }[];
}
export interface Person { id: string; name: string; trade: string; reason: string; value_usd: number; days_waiting: number; status: string; why: string }
export interface Talk extends Person {
  wave: number; urgent: boolean; closed: boolean; visit: string;
  talk: { text: string; say: string; source: string; note: string; result: string; urgent?: boolean }[];
}
export interface Visit { visit: string; day: string; window: string; trade: string; technician: string; out: boolean; by: string }
export interface Board { trades: Trade[]; people: Person[]; talks: Talk[]; visits: Visit[]; waves: number; pending: boolean; can_answer: boolean }
export interface Done { steps: Step[]; source: string; why: string; board: Board }

async function call<T>(path: string, body?: unknown, stop?: AbortSignal): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? { signal: stop } : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal: stop });
  } catch (e) {
    if ((e as Error).name === "AbortError") throw e;
    throw new Error("The server cannot be reached. It may be starting. Try again in a few seconds.");
  }
  const got = await r.json().catch(() => ({ detail: "The server gave an answer that cannot be read. Try again." }));
  if (!r.ok) throw new Error(typeof got.detail === "string" ? got.detail : "The server could not answer. Try again.");
  return got as T;
}

export const getSample = () => call<State>("/api/sample");
export const getBoard = (s: State, stop?: AbortSignal) => call<Board>("/api/board", s, stop);
export const send = (state: State, everyone: boolean) => call<Done>("/api/send", { state, everyone });
export const replies = (state: State) => call<Done>("/api/replies", state);
export const readOne = (state: State, id: string, text: string) => call<Done>("/api/read", { state, id, text });
