export type Line = { who: string; text: string; tone: string };
export type Side = { paid_times: number; bank_cents: number; booked_cents: number; tape: Line[]; faults: string[] };
export type Run = { attack: string; amount_cents: number; presses: number | null; plain: Side; guarded: Side };
export type Attack = { id: string; name: string; what: string };
export type Claim = {
  kind: "instant" | "ach" | "paper" | "void";
  state: "claimed" | "unknown" | "done" | "refused" | "cancelled" | "returned";
  reason: string | null;
  reference: string;
  created_at: string;
};
export type Check = {
  id: string; payer: string; payee: string; amount_cents: number; memo: string; created_at: string;
  held: Claim | null; note: string | null; claims: Claim[]; bank_cents: number; booked_cents: number;
};

export class Refused extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
  }
}

const KEY = "pay-once-visitor";
let visitorKey = "";

export const newKey = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, "0")).join("");

export function visitor(): string {
  if (visitorKey) return visitorKey;
  try {
    visitorKey = localStorage.getItem(KEY) ?? "";
  } catch {
    // Storage can be blocked. The key then lasts as long as the page.
  }
  if (!/^[0-9a-f]{32}$/.test(visitorKey)) visitorKey = newKey();
  try {
    localStorage.setItem(KEY, visitorKey);
  } catch {
    // As above.
  }
  return visitorKey;
}

export async function call<T>(method: string, path: string, body?: unknown, headers: Record<string, string> = {}): Promise<T> {
  let res: Response;
  try {
    res = await fetch("/api" + path, {
      method,
      headers: { ...(body === undefined ? {} : { "Content-Type": "application/json" }), ...headers },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: AbortSignal.timeout(30_000),
    });
  } catch {
    throw new Refused("The server did not answer. Check the connection and try again.", 0);
  }
  const data = await res.json().catch(() => null);
  if (!res.ok || data === null) throw new Refused(typeof data?.detail === "string" ? data.detail : "The server could not do that. Try again.", res.status);
  return data as T;
}
