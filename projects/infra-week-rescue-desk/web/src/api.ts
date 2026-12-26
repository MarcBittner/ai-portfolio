import type { Answer, Sample, State, Week } from "./types";

async function call<T>(url: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(url, body === undefined ? { signal: AbortSignal.timeout(60_000) } : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(60_000),
    });
  } catch {
    throw new Error("The planner did not answer. Your input is still here.");
  }
  const got = await r.json().catch(() => null);
  if (!r.ok || !got) throw new Error(got?.error ?? "The planner did not answer. Your input is still here.");
  return got as T;
}

export const getSample = () => call<Sample>("/api/sample");
export const readTables = (t: [string, string, string]) => call<Week>("/api/tables", { jobs: t[0], people: t[1], windows: t[2] });
export const getPlan = (s: State) =>
  call<Answer>("/api/plan", { week: s.week, events: s.events, steps: s.steps.map((x) => x.step), reserve: s.reserve, notice: s.notice });
