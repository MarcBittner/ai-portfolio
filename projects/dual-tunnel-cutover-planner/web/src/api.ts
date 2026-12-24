import type { Analysis, Package } from "./types";

async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? undefined : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new Error("The planner did not answer. Your edits are still here; try again.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok) {
    const d = data?.detail;
    throw new Error(typeof d === "string" ? d : Array.isArray(d) ? `${d[0].loc.slice(1).join(" ")}: ${d[0].msg}` : `Error ${r.status}`);
  }
  return data as T;
}

export const getSample = () => call<Package>("/api/sample");
export const analyze = (p: Package) => call<Analysis>("/api/analyze", p);
export const fix = (p: Package, ids: string[]) => call<Package>("/api/fix", { package: p, ids });
export const bridge = (p: Package) => call<Package>("/api/bridge", p);
