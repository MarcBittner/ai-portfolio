import type { Ask, Note, Result } from "./types";

async function call<T>(url: string, body: Ask): Promise<T> {
  let r: Response;
  try {
    r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(90_000) });
  } catch {
    throw new Error("The test bench did not answer. Your settings are still here.");
  }
  const got = await r.json().catch(() => null);
  if (!r.ok || !got) throw new Error(got?.error ?? "The test bench did not answer. Your settings are still here.");
  return got as T;
}

export const retest = (a: Ask) => call<Result>("/api/retest", a);
export const writeNote = (a: Ask) => call<Note>("/api/note", a);
