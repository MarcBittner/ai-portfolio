import type { Changes, Decision, Guards, Listing, Outcome, Scenario } from "../../server/types";

export interface Start {
  request: string;
  listing: Listing;
  scenarios: Scenario[];
  model: boolean;
}
export interface Reading {
  changes: Changes;
  by: "model" | "rule";
  why: string;
}
export interface Job {
  request: string;
  listing: Listing;
  reading: Reading;
}

const AWAY = "The server does not answer. It may be starting up. Try again in a few seconds.";

async function call<T>(url: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(url, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : undefined);
  } catch {
    throw new Error(AWAY);
  }
  if ([502, 503, 504].includes(r.status)) throw new Error(AWAY);
  const answer = (await r.json().catch(() => null)) as (T & { error?: string }) | null;
  if (!r.ok || !answer) throw new Error(answer?.error ?? `The server answered with ${r.status}. Try again.`);
  return answer;
}

export const start = () => call<Start>("/api/start");
export const read = (request: string) => call<Reading>("/api/read", { request });
export const run = ({ request, listing, reading }: Job, guards: Guards, scenario: number, decision?: Decision) => call<Outcome>("/api/run", { request, listing, changes: reading.changes, guards, scenario, decision });
