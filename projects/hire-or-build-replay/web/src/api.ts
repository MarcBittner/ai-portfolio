import type { Ask, CaseAnswer, Result } from "./types";

async function call<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const limit = AbortSignal.timeout(30_000);
  let response: Response;
  try {
    response = await fetch(path, {
      method: body ? "POST" : "GET", headers: body ? { "content-type": "application/json" } : {},
      body: body ? JSON.stringify(body) : undefined, signal: signal ? AbortSignal.any([signal, limit]) : limit,
    });
  } catch (e) {
    if (signal?.aborted) throw e;
    throw new Error(limit.aborted ? "The server took longer than 30 seconds. Try again." : "The server did not answer. Check the connection and try again.");
  }
  const data = await response.json().catch(() => null);
  if (!response.ok || data === null) throw new Error(data?.error ?? "The server could not answer this. Try again.");
  return data as T;
}

export const loadAsks = () => call<Ask[]>("/api/asks");
export const evaluate = (id: string, body: object, signal: AbortSignal) => call<Result>(`/api/asks/${id}/evaluate`, body, signal);
export const readCase = (id: string, body: object) => call<CaseAnswer>(`/api/asks/${id}/read`, body);
