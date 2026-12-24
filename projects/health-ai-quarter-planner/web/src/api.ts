import type { Hire, Plan, Portfolio, Reading, Way } from "./types";

async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? {} : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new Error("The planner did not answer. Your numbers are still here: try again in a moment.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok) {
    const d = data?.detail;
    throw new Error(Array.isArray(d) ? d.join("\n") : d || `The planner answered with an error (${r.status}).`);
  }
  return data as T;
}

export const getSample = () => call<Portfolio>("/api/sample");
export const getPlan = (portfolio: Portfolio, previous: Portfolio | null) => call<Plan>("/api/plan", { portfolio, previous });
export const getHires = (portfolio: Portfolio) => call<Hire[]>("/api/hires", { portfolio });
export const getWays = (portfolio: Portfolio, work: string) => call<Way[]>("/api/ways", { portfolio, work });
export const readText = (text: string) => call<Reading>("/api/read", { text });
export const sheetOut = (p: Portfolio) => call<{ csv: string }>("/api/sheet/out", p);
export const sheetIn = (portfolio: Portfolio, csv: string) => call<Portfolio>("/api/sheet/in", { portfolio, csv });
