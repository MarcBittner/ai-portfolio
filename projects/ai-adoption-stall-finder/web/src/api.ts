export type Status = "ok" | "broken" | "unknown" | "assumed";
export type Link = { key: string; label: string; status: Status; evidence: string };
export type Step = { action: string; link: string; title: string; detail: string; hours: number; days: number; weeks: number;
  start: number; end: number };
export type Group = {
  id: string; name: string; people: number; habit: number; habit_before: number | null; state: string; links: Link[];
  first_break: string | null; steps: Step[]; assumed: boolean;
  room: { people: number; hours: number; each: number; like: string };
  workshop: { verdict: "keep" | "hold"; why: string; hours: number; days: number } | null;
};
export type Planned = { id: string; name: string; steps: Step[]; hours: number; days: number; gain_hours: number;
  gain_people: number; must: boolean; unsafe: boolean };
export type LeftOut = { id: string; name: string; why: string; must: boolean; hours: number; days: number; gain_hours: number };
export type Settings = { goal: number; hours: number; days: number; weeks: number; licence: number; hour_value: number };
export type Files = Record<"people" | "groups" | "usage" | "workflows", string>;
export type Review = {
  weeks: number; latest: string; warnings: string[]; sample: boolean; groups: Group[];
  hidden: { groups: number; people: number }; links: Record<string, string>; actions: Record<string, string>; settings: Settings;
  headline: { groups: number; action: number; training: number; booked: number; hold: number; booked_hours: number;
    booked_days: number; hold_hours: number; hold_days: number };
  plan: { chosen: Planned[]; left_out: LeftOut[]; hours_used: number; days_used: number; gain_hours: number;
    gain_people: number; price_of_must: number; price_unit: string };
  money: { timed_week: number; claimed_week: number; value_month: number; licence_month: number; licences: number;
    steady: number; idle: number; idle_month: number; per_steady: number | null; break_even_week: number | null;
    groups: { id: string; name: string; steady: number; licensed: number; idle: number; timed_week: number;
      claimed_week: number; net_month: number }[] };
};
export type Ask = { files: Files | null; assume: Record<string, string[]>; must: string[]; settings: Settings };

export class ApiError extends Error {
  constructor(message: string, readonly problems: string[] = []) { super(message); }
}

export async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? undefined
      : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
        signal: AbortSignal.timeout(40_000) });
  } catch {
    throw new ApiError("The server did not answer.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok) {
    const detail = typeof data?.detail === "string" ? data.detail : `The request failed (${r.status}).`;
    throw new ApiError(detail, data?.problems ?? []);
  }
  if (data === null) throw new ApiError("The server sent no answer.");
  return data as T;
}
