export interface Channel { key: string; label: string; fixed: boolean; set_by: string | null; set_days_ago: number; recent: boolean }
export interface Check { kind: string; channel: string; result: string; speaker: string; detail: string; note: string; counts: string | null; fallen: boolean }
export interface NextCheck { kind: string; channel: string; label: string; settles: boolean; helps: boolean; why: string }
export interface Pay { routing: string; number: string }
export interface Case {
  id: number; payee: string; amount: number; story: string; account: string; signers: string[]; version: number; scripted: boolean; shared: boolean;
  pay: { new: Pay; old: Pay | null };
  status: "verified" | "hold" | "refused"; reason: string; takeovers: string[] | null; controlled: string[];
  channels: Channel[]; checks: Check[]; next: NextCheck[]; link: string | null; events: { at: string; text: string }[];
}
export interface DeskData { cases: Case[]; api_key: string; own: string; recent_days: number }

export class ApiError extends Error {
  constructor(message: string, readonly status: number) { super(message); }
}

export async function call<T>(path: string, body?: unknown): Promise<T> {
  const token = document.cookie.match(/csrftoken=([^;]+)/)?.[1] ?? "";
  let reply: Response;
  try {
    reply = await fetch(path, body === undefined ? {} : {
      method: "POST", headers: { "Content-Type": "application/json", "X-CSRFToken": token }, body: JSON.stringify(body),
    });
  } catch {
    throw new ApiError("The desk cannot be reached. Nothing was changed. Try again.", 0);
  }
  const data = await reply.json().catch(() => null);
  if (!reply.ok || data === null) throw new ApiError(data?.error ?? "The desk did not answer. Try again.", reply.status);
  return data as T;
}
