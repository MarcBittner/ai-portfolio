export type Category = { key: string; label: string; minutes: number; per_week: number; hours_per_week: number; routine_hours_per_week: number; routine_share: number };
export type Backlog = { weeks: number; total: number; categories: Category[]; guards: Record<string, string> };
export type Result = { id: string; center: string; text: string; person_did: string; agent_did: string; verdict: "unsafe" | "differs" | "agrees"; why: string; steps: string[] };
export type Run = { tickets: number; hours_saved: number; ship: boolean; checks: { name: string; value: string; need: string; ok: boolean }[]; results: Result[] };
export type Shipped = { week: number; targets: string[]; hours_saved: number; summary: string };
export type Opinion = { proposed: string | null; final: string; source: string; note: string; reply: string };
export type Experiment = { targets: string[]; guards: string[]; goal_hours: number };

export async function call<T>(path: string, body?: unknown, method = body ? "POST" : "GET"): Promise<T> {
  const r = await fetch(path, { method, headers: body ? { "content-type": "application/json" } : {}, body: body ? JSON.stringify(body) : undefined });
  const data = await r.json().catch(() => null);
  if (!r.ok) throw new Error(typeof data?.detail === "string" ? data.detail : `Request failed (${r.status})`);
  return data as T;
}
