import type { Review, Workspace } from "./types";

export class Refused extends Error {
  constructor(public problems: string[], public status = 0) { super(problems.join(" ")); }
}

async function send<T>(path: string, body: unknown, signal?: AbortSignal): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? { signal } : { method: "POST", signal, headers: { "content-type": "application/json" }, body: typeof body === "string" ? body : JSON.stringify(body) });
  } catch (e) {
    if (signal?.aborted) throw e;
    throw new Refused(["The server did not answer, so the last step did nothing. Your earlier changes are kept in this browser."]);
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || data === null) throw new Refused(data?.problems ?? ["The server did not answer as expected, so the last step did nothing. Your earlier changes are kept in this browser."], r.status);
  return data as T;
}

export const sample = () => send<Workspace>("/api/sample", undefined);
export const review = (w: Workspace, signal?: AbortSignal) => send<Review>("/api/review", w, signal);
export const ask = <T,>(path: string, workspace: Workspace, capability: string, text = "") => send<T>(path, { workspace, capability, text });
