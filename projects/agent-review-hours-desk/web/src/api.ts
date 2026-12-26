import type { Answer, Desk, Fault, Sample, TestRun } from "./types.ts";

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
    r = await fetch(path, { signal: AbortSignal.timeout(90_000), ...(body !== undefined && { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) }) });
  } catch {
    throw new Refused("The server did not answer. Check your connection and try again.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || data === null) throw new Refused(data?.detail ?? "The server gave no answer that can be read. Try again.", data?.faults ?? []);
  return data as T;
}

export const getSample = () => call<Sample>("/api/sample");
export const getPlan = (d: Desk) => call<Answer>("/api/plan", { tables: d.tables, today: d.today, version: d.version, limit: d.limit, hours: d.hours, stand_in: d.run?.by === "rules" });
export const runTest = () => call<TestRun>("/api/known-bug-test", {});
