export type Skill = "edge" | "cloud" | "network";
export interface Engineer { name: string; place: "EU" | "US"; skills: Skill[]; days: number }
export interface Planned { name: string; owner: string; days: number; fixed: boolean }
export interface Setup { team: Engineer[]; planned: Planned[]; target: number; first: "promises" | "hours" }
export interface Site { name: string; customer: string; region: string; cams: number; up: boolean; now: number; week: number; faults: string[]; last: Record<string, number | string> }
export interface Fault {
  id: string; kind: string; title: string; fix: string; skill: Skill; days: number; wait: number; needs_eu: boolean;
  cams: number; daily: number; starts: number; starts_at: string; since_hours: number; sites: Record<string, { evidence: string; lost: number; starts: number }>;
}
export interface Work { fault: string; first: number; days: number; back: string; wait: boolean }
export interface Customer { cams: number; watched: number; lost: number; broken: boolean }
export interface Plan {
  lost: number; broken: number; proven: boolean; stopped: Record<string, number>; left: Record<string, string>; at_risk: Record<string, number>;
  work: Record<string, Work[]>; customers: Record<string, Customer>;
}
export interface Reason { fault: string; back: string; instead: string; saved: number }
export interface Week {
  from: string; to: string; lines: number; max_faults: number; sites: Site[]; faults: Fault[]; best: Plan; tickets: Plan; why: Reason[];
  team_note: string; customer_notes: Record<string, string>;
}

async function call<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal } : { signal });
  } catch (e) {
    if (signal?.aborted) throw e;
    throw new Error("The server does not answer. Your changes are still here. Try again in a moment.");
  }
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new Error((res.status < 500 && typeof data?.message === "string" && data.message) || "The server could not finish this. Your changes are still here. Try again.");
  return data as T;
}

export const loadSample = () => call<Setup>("/api/sample");
export const planWeek = (s: Setup, log: string | null, signal?: AbortSignal) => call<Week>("/api/week", { ...s, log }, signal);
