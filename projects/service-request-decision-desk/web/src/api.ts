export interface Request {
  id: number; participant: string; service: string; ask: string; received: string; due: string; daysLeft: number;
  required: string[]; signed: string[]; missing: string[]; status: "open" | "approved" | "denied";
  extensionReason: string | null; denialReason: string | null; letter: string | null; letterApproved: boolean; audit: string[];
}
export interface Check {
  id: number; received: string; receivedDay: string; extended: boolean; legacyDue: string; newDue: string; daysLate: number;
}

export async function call<T>(path: string, body?: unknown, method = body === undefined ? "GET" : "POST"): Promise<T> {
  const res = await fetch(path, {
    method,
    headers: body === undefined ? {} : { "content-type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) throw new Error((await res.json().catch(() => null))?.error ?? `Request failed (${res.status})`);
  return res.status === 204 ? (undefined as T) : res.json();
}
