export type Action = "send" | "correct" | "ask" | "wait" | "fix" | "person" | "done";
export type Step = { control: string; at: string; frequency: string; state: string; text: string };
export type Decision = { id: string; action: Action; why: string; frequency: string; original: string; due: string; left: number | null; steps: Step[] };
export type Field = "member_id" | "member_dob" | "dx" | "relation" | "cpt";
export type Claim = Record<Field | "id" | "patient" | "dob" | "member_name" | "payer" | "service_date" | "charge", string> & { decision: Decision; evidence: Partial<Record<Field, string>> };
export type Sent = { seq: number; kind: string; control: string; at: string; body: string; arrived: number; visible: string | null };
export type Desk = { id: string; now: string; log: { at: string; text: string }[]; files: Sent[]; claims: Claim[]; sources: Partial<Record<Field, string>> };
export type Suggestion = { field: Field | ""; value: string; reason: string; by: "model" | "rules"; note: string; source: string };
export type Own = { claims: { id: string; patient: string; payer: string; charge: string; decision: Decision }[]; files: number; loose: number };

export class Refused extends Error {
  constructor(message: string, readonly status = 0) { super(message); }
}

export async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? { signal: AbortSignal.timeout(30_000) } : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(45_000) });
  } catch {
    throw new Refused("The server did not answer. Your desk is still here. Try again in a moment.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || data === null) throw new Refused(typeof data?.detail === "string" ? data.detail : "The server could not do this. Try again in a moment.", r.status);
  return data as T;
}

const KEY = "claim-resend-desk";

export function keep(d: Desk): void {
  try { localStorage.setItem(KEY, JSON.stringify(d)); } catch { /* a full or closed store only costs the way back after a restart */ }
}

export function kept(): Desk | null {
  try { return JSON.parse(localStorage.getItem(KEY) ?? "null") as Desk | null; } catch { return null; }
}

/** Puts a desk that the server lost back from the copy in this browser. */
export const bringBack = ({ now, claims, files, log }: Desk) => call<Desk>("/api/desks/restore", { now, claims, files, log });

/** Runs one step. If the server restarted and lost the desk, the desk is put back first and the step is run again. */
export async function step<T>(desk: Desk, path: string, body: unknown): Promise<{ data: T; desk: Desk }> {
  try {
    return { data: await call<T>(`/api/desks/${desk.id}${path}`, body), desk };
  } catch (e) {
    if (!(e instanceof Refused) || e.status !== 404) throw e;
    const back = await bringBack(desk);
    return { data: await call<T>(`/api/desks/${back.id}${path}`, body), desk: back };
  }
}
