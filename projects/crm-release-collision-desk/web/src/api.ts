import type { Work } from "./types";

export async function call<T>(path: string, work?: Pick<Work, "workspace" | "included" | "fixes">, signal?: AbortSignal): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, work ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ workspace: work.workspace, included: work.included, fixes: work.fixes }), signal } : { signal });
  } catch (e) {
    if ((e as Error).name === "AbortError") throw e;
    throw new Error("The server did not answer. Your work is still here.");
  }
  const body = await r.json().catch(() => null);
  if (!r.ok || body === null) throw new Error(body?.detail ?? `The server answered with ${r.status}. Your work is still here.`);
  return body as T;
}
