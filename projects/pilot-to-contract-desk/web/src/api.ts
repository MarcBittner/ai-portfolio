import type { Answer, Check, Clause, Desk, Facts, Fault, Sample } from "./types.ts";

export class Refused extends Error {
  faults: Fault[];
  constructor(message: string, faults: Fault[] = []) {
    super(message);
    this.faults = faults;
  }
}

async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Refused("The server did not answer. Check your connection and try again.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || data === null) throw new Refused(data?.detail ?? "The server gave no answer that can be read. Try again.", data?.faults ?? []);
  return data as T;
}

export const getSample = () => call<Sample>("/api/sample");
export const getAnswer = (d: Desk) => call<Answer>("/api/desk", {
  tables: d.tables, bar: d.bar, person_hour: d.person_hour, credit: d.credit, draft_design: d.draft_design, forced: d.forced, plan: d.plan,
});
export const getClause = (f: Facts) => call<Clause>("/api/clause", f);
export const checkClause = (facts: Facts, text: string) => call<{ checks: Check[] }>("/api/check", { facts, text });
