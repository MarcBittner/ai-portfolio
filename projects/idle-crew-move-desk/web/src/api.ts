export type Tables = Record<string, string>;
export type Settings = { today: string; trucks: number; idle_cost: number; late_cost: number; mile_cost: number };
export type Booking = { crew: string; job: string; start: string; end: string };
export type Change = { event: string; version: number | null; from: Booking | null; to: Booking };
export type Note = { key: string; to: string; text: string };
export type Move = {
  id: string; crew: string; kind: "pull" | "take" | "book"; job: string; name: string; state: string | null; donor: string | null;
  haul: string | null; start: string; end: string; miles: number; idleSaved: number; lateSaved: number; extraMiles: number;
  value: number; today: boolean; reasons: string[]; others: { job: string; name: string; why: string }[]; changes: Change[];
  notes: Note[];
};
export type CrewRow = {
  name: string; code: string; verdict: string; why: string[]; job: string | null; jobName: string | null; state: string | null;
  waits: boolean; past: { run: number | null; span: number; idle: number | null; tons: number | null }[]; booked: (string | null)[]; free: number | null;
  swap: string | null; blocked: { job: string; name: string; why: string }[];
};
export type Board = {
  today: string; moves: Move[]; value: number; complete: boolean; truckWorth: number; standing: string[]; standingCost: number;
  differs: string[]; unknown: string[]; calls: { crew: string; verdict: string; ask: string }[]; briefing: { body: { text: string }[] };
  days: string[]; crews: CrewRow[];
};
export type Changed = { event: string; what: string };

export class ApiError extends Error {
  constructor(message: string, readonly table?: string, readonly line?: number, readonly changed?: Changed[]) { super(message); }
}

export async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, {
      signal: AbortSignal.timeout(30000),
      ...(body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
    });
  } catch { throw new ApiError("The server did not answer. Wait a moment, then try again."); }
  const data = await r.json().catch(() => null);
  if (!r.ok || !data) throw new ApiError(data?.message ?? "The server could not answer this.", data?.table, data?.line, data?.changed);
  return data as T;
}

const day = (iso: string) => new Date(iso + "T12:00:00");
export const short = (iso: string) => {
  const d = day(iso);
  return `${d.toLocaleDateString("en-US", { weekday: "short" })} ${d.toLocaleDateString("en-US", { month: "short" })} ${d.getDate()}`;
};
export const letter = (iso: string) => day(iso).toLocaleDateString("en-US", { weekday: "narrow" });
export const dayNumber = (iso: string) => day(iso).getDate();
export const usd = (n: number) => (n < 0 ? "−$" : "$") + Math.abs(Math.round(n)).toLocaleString("en-US");
export const count = (n: number, one: string, many = one + "s") => `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;
