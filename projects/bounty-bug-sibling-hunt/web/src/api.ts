import type { State } from "./types";

const fresh = () => crypto.getRandomValues(new Uint32Array(4)).join("-");

// One copy of the data per tab, kept over a reload. A browser may refuse storage; then the copy lasts until the reload.
function visitId(): string {
  try {
    const id = sessionStorage.getItem("visit") ?? fresh();
    sessionStorage.setItem("visit", id);
    return id;
  } catch {
    return fresh();
  }
}
const visit = visitId();

export async function call(path: string, method = "POST", body?: unknown): Promise<State> {
  const r = await fetch(path, {
    method,
    headers: { "x-visit": visit, ...(body ? { "content-type": "application/json" } : {}) },
    body: body ? JSON.stringify(body) : undefined,
    signal: AbortSignal.timeout(30_000),
  }).catch(() => {
    throw new Error("The server did not answer. Try again in a moment.");
  });
  if (!r.ok) {
    const detail = (await r.json().catch(() => null))?.detail;
    throw new Error(typeof detail === "string" ? detail : "The server could not do that. Try again in a moment.");
  }
  return r.json();
}
