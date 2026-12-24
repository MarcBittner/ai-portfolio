import type { Action, Comparison, Investigation, Settings } from "./types";

async function post<T>(path: string, body: unknown, signal: AbortSignal): Promise<T> {
  const response = await fetch(path, {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal,
  });
  const data = await response.json().catch(() => null);
  if (response.ok && data) return data as T;
  const detail = data?.detail;
  if (typeof detail === "string") throw new Error(detail);
  if (Array.isArray(detail)) throw new Error(`${detail[0].loc.slice(1).join(" ")}: ${detail[0].msg}`);
  throw new Error(`The server answered ${response.status}. Try again.`);
}

export const investigate = (log: string | null, actions: Action[], target_s: number, signal: AbortSignal) =>
  post<Investigation>("/api/investigate", { log, actions, target_s }, signal);

export const compare = (log: string | null, target_s: number, settings: Settings, signal: AbortSignal) =>
  post<Comparison>("/api/compare", { log, target_s, ...settings }, signal);

export async function sampleLog(): Promise<string> {
  const response = await fetch("/api/sample");
  if (!response.ok) throw new Error(`The server answered ${response.status}. Try again.`);
  return response.text();
}
