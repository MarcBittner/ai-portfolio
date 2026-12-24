import type { Imported, Plan, Scenario, Stress } from "./types";

export const UNREACHABLE = "The planner did not answer. Your settings are kept in this browser.";

async function call(path: string, body?: unknown, signal?: AbortSignal): Promise<Response> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? { signal } : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal,
    });
  } catch (e) {
    if (signal?.aborted) throw e;
    throw new Error(UNREACHABLE);
  }
  if (r.ok) return r;
  const detail = await r.json().then((d) => d.detail, () => null);
  throw new Error(typeof detail === "string" ? detail : UNREACHABLE);
}

const json = async <T,>(path: string, body?: unknown, signal?: AbortSignal) => (await call(path, body, signal)).json() as Promise<T>;

export const getSample = async (): Promise<Scenario> => {
  const s = await json<Omit<Scenario, "tickets_csv">>("/api/sample");
  return { ...s, playbook: {}, tickets_csv: null };
};
export const getSampleTickets = async () => (await call("/api/sample/tickets.csv")).text();
export const getPlan = (s: Scenario, signal: AbortSignal) => json<Plan>("/api/plan", s, signal);
export const getStress = (s: Scenario, signal: AbortSignal) => json<Stress>("/api/stress", s, signal);
export const importFiles = (offices_csv: string, team_csv: string, tickets_csv: string) =>
  json<Imported>("/api/import", { offices_csv, team_csv, tickets_csv });
