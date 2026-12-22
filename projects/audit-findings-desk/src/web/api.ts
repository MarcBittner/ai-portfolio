import type { Draft, Past, Step } from "../server/assist.js";
import type { Action, Level, Status } from "../server/rules.js";

export type { Action, Draft };
export type User = { id: number; label: string; role: "researcher" | "reviewer" | "client" };
export type Engagement = { id: number; name: string; scope: string; client: string };
export type Finding = Draft & { id: number; severity: Level; status: Status; fix_commit: string | null };
export type Detail = Finding & { internal_notes?: string; actions: Action[]; history: { action: string; actor: string; at: string }[] };
export type Assisted = { notes: string; draft: Draft | null; source: string; steps: Step[]; similar: Past[] };

export async function call<T>(user: number, path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, {
    method: body === undefined ? "GET" : "POST",
    headers: { "x-user-id": String(user), ...(body === undefined ? {} : { "content-type": "application/json" }) },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error ?? res.statusText);
  return data as T;
}
