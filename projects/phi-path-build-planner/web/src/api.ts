import type { Note, Plan, Sample, Shown, State, Tried } from "./types";

const visitor = Math.random().toString(36).slice(2, 12);

async function call<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, {
      signal, method: body ? "POST" : "GET", body: body ? JSON.stringify(body) : undefined,
      headers: { "content-type": "application/json", "x-visitor-id": visitor },
    });
  } catch (e) {
    if (signal?.aborted) throw e;
    throw new Error("The server did not answer.");
  }
  const d = await r.json().catch(() => null);
  if (!r.ok || d === null) throw new Error(typeof d?.detail === "string" ? d.detail : "The server did not answer.");
  return d as T;
}

export const getSample = () => call<Sample>("/api/sample");
export const getPlan = (s: State, signal: AbortSignal) =>
  call<{ designs: Shown[]; plan: Plan | null }>("/api/plan", s, signal);
export const tryFixes = (text: string, fixes: string[], signal: AbortSignal) =>
  call<Tried>("/api/try", { text, fixes }, signal);
export const getNote = (s: State, signal: AbortSignal) => call<Note>("/api/note", s, signal);
