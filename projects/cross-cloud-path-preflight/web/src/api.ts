import type { Changes, PathSpec, Reads, Report } from "./types";

async function call<T>(url: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(url, body === undefined ? undefined : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Error("The server did not answer. Your work is still on this page. Try again in a moment.");
  }
  const text = await r.text();
  let data: unknown = null;
  try {
    data = JSON.parse(text);
  } catch {
    /* handled below */
  }
  if (!r.ok || data === null) throw new Error((data as { error?: string } | null)?.error ?? "The server could not do this check. Your work is still on this page. Try again in a moment.");
  return data as T;
}

export const getSample = () => call<{ paths: PathSpec[]; reads: Reads }>("/api/sample");
export const check = (plan: unknown, paths: PathSpec[], changes: Changes) => call<Report>("/api/check", { plan, paths, changes });
export const record = (plan: unknown, paths: PathSpec[], changes: Changes) => call<{ text: string }>("/api/record", { plan, paths, changes });
