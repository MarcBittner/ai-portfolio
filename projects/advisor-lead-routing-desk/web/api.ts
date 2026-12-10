export const session = (() => {
  const key = "desk-session";
  let id = localStorage.getItem(key);
  if (!id) localStorage.setItem(key, (id = Math.random().toString(36).slice(2) + Date.now().toString(36)));
  return id;
})();

export async function api<T>(path: string, body?: object): Promise<T> {
  const res = await fetch(path, {
    method: body ? "POST" : "GET",
    headers: { "content-type": "application/json", "x-session": session },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) throw new Error((await res.json().catch(() => null))?.message ?? `HTTP ${res.status}`);
  return res.json();
}

export type Sample = { id: string; title: string; shows: string; metro: string; language: string; text: string };
export type Config = { samples: Sample[]; metros: string[]; languages: string[]; modelAvailable: boolean };
export type Advisor = { id: string; name: string; metros: string[]; specialties: string[]; languages: string[]; open: number; capacity: number };
export type Reading = { careType: string; urgency: string; summary: string };
export type Summary = Reading & { source: "model" | "rules"; label: string; checks: { name: string; ok: boolean; detail: string }[]; rejected?: Reading };
export type Decision = { advisor: Advisor | null; strategy: string; candidates: { id: string; name: string; score: number | null; why: string }[] };
export type LeadEvent = { seq: number; atMs: number; type: string; detail: string; data?: unknown; status: string };
export type Eval = { cases: number; passed: boolean; metrics: { name: string; score: number; gate: number }[]; misses: { text: string; expected: string; got: string }[] };
export type Arm = { strategy: string; leads: number; assignedPct: number; specialistPct: number; busiestAdvisorPct: number };
