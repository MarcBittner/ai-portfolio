import type { Analysis, Package } from "./types";
import { refusal } from "./view";

const AWAY = "The planner did not answer. Nothing on this page is lost. Wait a few seconds and press the button again.";

async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? { signal: AbortSignal.timeout(60_000) } : {
      signal: AbortSignal.timeout(60_000), method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new Error(AWAY);
  }
  const data = await r.json().catch(() => null);
  if (!r.ok) {
    const d = data?.detail;
    throw new Error(typeof d === "string" ? d : Array.isArray(d) ? refusal(body, d) : AWAY);
  }
  if (data === null) throw new Error(AWAY);
  return data as T;
}

export const getSample = () => call<Package>("/api/sample");
export const analyze = (p: Package) => call<Analysis>("/api/analyze", p);
export const fix = (p: Package, ids: string[]) => call<Package>("/api/fix", { package: p, ids });
export const bridge = (p: Package) => call<Package>("/api/bridge", p);
