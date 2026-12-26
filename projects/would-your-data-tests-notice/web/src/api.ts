export type State = "caught" | "warned" | "missed" | "harmless";
export interface County { county: string; right: number[]; wrong: number[]; off: number }
export interface Effect { totals: { label: string; right: number; wrong: number; percent: number }[]; counties: County[]; more: number; off: number }
export interface Fault { id: string; title: string; story: string; seen: number; state: State; by: string[]; effect: Effect; diff: { file: string; old: string; new: string } | null; table: string; silent: boolean }
export interface Plan { minutes: number; gain: number; faults: string[]; tests: { label: string; minutes: number; sees: string[]; yaml: string }[] }
export interface Program {
  id: string; name: string; owner: string; tests: number; green: number; red: string[]; noisy: string[]; idle: string[]; skipped: string[]; tried: number; wolf: number;
  faults: Fault[]; reach: number; yearly: number; worst: string | null; plan: Plan; all: Plan;
}
export interface Review { programs: Program[]; tests: number; green: number; planted: number; reach: number; yearly: number; after: number; minutes: number; template: { kind: string; programs: string[] }[] }
export interface Base { today: string; files: Record<string, string>; sql: Record<string, Record<string, string>>; kinds: { kind: string; arguments: string[]; minutes: number }[] }
export interface Given { files: Record<string, string>; tolerance: number; hours: number }
export interface OwnFault { id: string; title: string; state: State; by: string[]; off: number; right: number; wrong: number; silent: boolean; rows: { group: string; right: number; wrong: number }[] }
export interface Own { figure: string | null; group: string; label: string; numbers: string[]; texts: string[]; tests: number; red: string[]; skipped: string[]; faults: OwnFault[]; reach: number; add: { label: string; minutes: number }[]; yaml: string }

export class Refused extends Error {}

export async function call<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? { signal } : { method: "POST", signal, headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch (e) {
    if (signal?.aborted) throw e;
    throw new Refused("The server did not answer. Your changes are kept in this browser. Try again.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || data === null) throw new Refused(data?.problem ?? "The server did not answer as expected. Try again.");
  return data as T;
}

export const saying = (e: unknown) => (e instanceof Refused ? e.message : "Something went wrong on this page. Reload it.");
