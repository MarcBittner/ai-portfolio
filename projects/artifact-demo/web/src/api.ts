import type { Proposal, Recheck, State } from "./types";

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, {
    ...init,
    headers: init?.body ? { "content-type": "application/json" } : undefined,
  });
  const text = await r.text();
  if (!r.ok) {
    let detail = text;
    try {
      const d = JSON.parse(text).detail;
      detail = typeof d === "string" ? d : JSON.stringify(d);
    } catch {
      /* keep raw text */
    }
    throw new Error(detail || `request failed (${r.status})`);
  }
  return (text ? JSON.parse(text) : text) as T;
}

const post = (body: unknown): RequestInit => ({ method: "POST", body: JSON.stringify(body) });

export const getState = () => call<State>("/api/state");
export const reset = () => call<State>("/api/reset", { method: "POST" });
export const propose = (finding_id: string, use_model: boolean) =>
  call<Proposal>("/api/proposals", post({ finding_id, use_model }));
export const recheck = (id: string) => call<Recheck>(`/api/proposals/${id}/recheck`, { method: "POST" });
export const decide = (id: string, decision: "approve" | "reject", reviewer: string) =>
  call<State>(`/api/proposals/${id}/decision`, post({ decision, reviewer }));
export const exportBom = () => call<string>("/api/bom/export");
