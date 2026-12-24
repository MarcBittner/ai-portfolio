import type { Action, Comparison, Investigation, Settings } from "./types";

const TIMEOUT_MS = 40_000;

async function reach(path: string, init: RequestInit = {}): Promise<Response> {
  // AbortSignal.any is missing on phones from before 2024.
  const stop = new AbortController();
  setTimeout(() => stop.abort(), TIMEOUT_MS);
  init.signal?.addEventListener("abort", () => stop.abort());
  try {
    return await fetch(path, { ...init, signal: stop.signal });
  } catch {
    throw new Error("The server did not answer. Your log and repairs are still in this tab.");
  }
}

async function post<T>(path: string, body: unknown, signal: AbortSignal): Promise<T> {
  const response = await reach(path, {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal,
  });
  const data = await response.json().catch(() => null);
  if (response.ok && data) return data as T;
  const detail = data?.detail;
  if (typeof detail === "string") throw new Error(detail);
  throw new Error(`The server answered ${response.status}. Try again.`);
}

export const investigate = (log: string | null, actions: Action[], target_s: number, signal: AbortSignal) =>
  post<Investigation>("/api/investigate", { log, actions, target_s }, signal);

export const compare = (log: string | null, target_s: number, settings: Settings, signal: AbortSignal) =>
  post<Comparison>("/api/compare", { log, target_s, ...settings }, signal);

export async function sampleLog(): Promise<string> {
  const response = await reach("/api/sample");
  if (!response.ok) throw new Error(`The server answered ${response.status}. Try again.`);
  return response.text();
}
