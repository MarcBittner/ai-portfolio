import type { Assessment, Receptor, Unit, Weather } from "../../server/rules";

export type UnitDay = Unit & Assessment & { weather: Weather; request: { id: string; status: "pending" | "approved" | "returned"; note: string } | null };
export type Meta = { database: string; days: string[]; receptors: Receptor[] };
export type Entry = { id: string; actor: string; action: string; detail: string; logged_at: string };
export type Live = Assessment & { weather: Weather & { hour: number } };
export type Role = "planner" | "officer" | "viewer";

let visitor = "";
function visitorId() {
  if (visitor) return visitor;
  try { visitor = localStorage.getItem("visitor") ?? ""; } catch { /* storage blocked */ }
  if (!visitor) visitor = crypto.randomUUID();
  try { localStorage.setItem("visitor", visitor); } catch { /* storage blocked */ }
  return visitor;
}

export async function call<T>(path: string, role: Role, body?: unknown): Promise<T> {
  const res = await fetch(`/api${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: { "x-visitor": visitorId(), "x-role": role, ...(body === undefined ? {} : { "content-type": "application/json" }) },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({ error: `The server answered ${res.status}` }));
  if (!res.ok) throw new Error(data.error);
  return data as T;
}
