import type { Desk, Draft, Result, Sample } from "./types";

async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? undefined : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(45000),
    });
  } catch {
    throw new Error("The server did not answer. Your batch is still here: try again in a moment.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || data === null) throw new Error(typeof data?.detail === "string" ? data.detail : `The server answered ${r.status}. Try again.`);
  return data as T;
}

export const api = {
  sample: () => call<Sample>("/api/sample"),
  check: ({ id: _id, open: _open, ...desk }: Desk) => call<Result>("/api/check", desk),
  repair: (item: string, terms: string) => call<Draft>("/api/repair", { item, terms }),
};
