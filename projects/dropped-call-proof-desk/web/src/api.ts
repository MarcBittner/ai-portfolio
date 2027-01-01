import type { Call, Kind, Review, Settings } from "./types";

async function ask<T>(path: string, init?: RequestInit): Promise<T> {
  let answer: Response;
  try {
    answer = await fetch(path, { ...init, signal: init?.signal ?? AbortSignal.timeout(60_000) });
  } catch (error) {
    if (init?.signal?.aborted) throw error;
    throw new Error("The desk did not answer. Check your connection and try again.");
  }
  const body = await answer.json().catch(() => null);
  if (!answer.ok) throw new Error(typeof body?.detail === "string" ? body.detail : "The desk could not do that. Try again in a moment.");
  return body as T;
}

const json = (body: unknown, signal?: AbortSignal): RequestInit =>
  ({ method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal });

export const start = () => ask<{ settings: Settings; tickets: string[] }>("/api/tickets");
export const replay = (settings: Settings) => ask<Review>("/api/replay", json(settings));
export const openTicket = (id: string, settings: Settings, leave_out: Kind[], signal: AbortSignal) =>
  ask<Call>(`/api/tickets/${id}`, json({ settings, leave_out }, signal));
export const evidencePath = (id: string, kind: Kind) => `/api/tickets/${id}/evidence/${kind}`;
export const checkFiles = (form: FormData) =>
  ask<{ notes: string[]; calls: Call[] }>("/api/check", { method: "POST", body: form });
