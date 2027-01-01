import type { Move, Plan, Review } from "./types";

async function call<T>(path: string, body?: unknown): Promise<T> {
  const stop = new AbortController();
  const timer = setTimeout(() => stop.abort(), 45_000);
  let response: Response;
  try {
    response = await fetch(path, {
      signal: stop.signal,
      ...(body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
    });
  } catch {
    throw new Error("The server did not answer. Your plan is kept in this browser. Try again in a moment.");
  } finally {
    clearTimeout(timer);
  }
  const data = await response.json().catch(() => null);
  if (!response.ok || data === null) throw new Error(data?.error ?? "The server did not answer. Your plan is kept in this browser. Try again in a moment.");
  return data as T;
}

export const api = {
  sample: () => call<Plan>("/api/sample"),
  review: (plan: Plan, promise: string | null) => call<Review>("/api/review", { plan, promise }),
  apply: (plan: Plan, moves: Move[]) => call<{ plan: Plan }>("/api/apply", { plan, moves }),
  importList: (plan: Plan, text: string, today: string) =>
    call<{ plan: Plan; report: { work: number; finished: number; skipped: string[] } }>("/api/import", { plan, text, today }),
  example: () => call<{ text: string }>("/api/import/example"),
};
