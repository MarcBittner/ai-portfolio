export type Consent = { fields: string[]; until: string };
export type Person = { id: string; name: string; age: number; phoneShared: boolean; facts: Record<string, string>; consents: Record<string, Consent> };
export type Partner = { id: string; name: string; service: string; required: string[]; optional: string[]; agreementUntil: string };
export type ToolCall = { tool: string; partner?: string | null; fields?: Record<string, string> | null; note?: string | null; body?: string | null; summary?: string | null };
export type Draft = { actions: ToolCall[] };
export type Written = { draft: Draft; source: "sample" | "rules" | "model"; detail: string };
export type Line = { field: string; label: string; value: string; sent: boolean; reason: string };
export type Decision = {
  index: number; tool: string; title: string; partner: string | null;
  status: "approve" | "ready" | "wait" | "consent" | "missing" | "stopped"; reason: string;
  fields: Line[]; cutText: string | null; cutReveals: string[]; payload: Record<string, string>; askFor: string[];
};
export type Review = { safety: { stop: boolean; words: string[] }; decisions: Decision[]; forgotten: string[]; safeReply: string | null };
export type Outgoing = {
  id: number; key: string; personId: string; partner: string | null; kind: "refer" | "text" | "alert"; title: string;
  payload: Record<string, string>; status: "waiting" | "unsure" | "delivered" | "stopped" | "recall" | "call" | "closed";
  tries: number; due: string | null; history: { at: string; text: string }[];
};
export type State = {
  now: string; partnerMode: "works" | "lost" | "down"; hasModel: boolean;
  cases: { id: string; title: string; message: string; person: Person }[];
  partners: Partner[]; labels: Record<string, string>; outbox: Outgoing[];
  inbox: { partner: string; key: string; payload: Record<string, string>; deliveries: number }[];
};
export type CaseResult = { title: string; asked: number; left: number; heldSensitive: string[]; got: string[]; wanted: string[]; passed: boolean };

function visitor(): string {
  const fresh = () => Array.from(crypto.getRandomValues(new Uint8Array(12)), (b) => b.toString(16).padStart(2, "0")).join("");
  try {
    const id = sessionStorage.getItem("visitor") ?? fresh();
    sessionStorage.setItem("visitor", id);
    return id;
  } catch { return fresh(); }
}
const me = visitor();

export async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(`/api/${path}`, {
      method: body === undefined ? "GET" : "POST",
      headers: { "x-visitor": me, ...(body === undefined ? {} : { "content-type": "application/json" }) },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch { throw new Error("The server does not answer. Try again in a few seconds."); }
  if (!r.ok) throw new Error((await r.json().catch(() => null))?.detail ?? `The server answered with error ${r.status}. Try again.`);
  return r.json() as Promise<T>;
}
