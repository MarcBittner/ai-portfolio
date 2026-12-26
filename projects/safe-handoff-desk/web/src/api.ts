export type Ruling = "Goes" | "Ask" | "Unclear" | "Held";
export type PhoneUse = "Mine" | "Shared" | "Stopped";
export type SendState = "Sending" | "Unknown" | "NotReceived" | "Refused" | "Delivered";
export type Finding = { where: "email" | "text" | "note"; words: string; why: string; kind: string | null };
export type Line = { kind: string; shown: string; ruling: Ruling; why: string; agreed: boolean; required: boolean; choices: string[]; options: { value: string; label: string }[] };
export type Send = {
  key: string; state: SendState; attempts: number; problem: string; textSent: string | null; textWhy: string | null; partnerName: string;
  payload: Record<string, string>; nextCheck: string | null; same: boolean; withdrawn: string[]; removed: string[]; copy: Record<string, string> | null;
};
export type View = {
  id: string; name: string; age: number; county: string; phoneNumber: string; phoneUse: PhoneUse; phone: PhoneUse; message: string; partnerId: string; partnerName: string;
  checked: boolean; takenAt: string | null; danger: boolean; stopped: boolean; spans: { start: number; length: number; kind: string; ruling: Ruling; source: string }[];
  lines: Line[]; blockers: string[]; payload: Record<string, string>; note: string; noteBy: "rules" | "model" | "you"; noteFindings: Finding[];
  text: { body: string | null; why: string }; hash: string; notCovered: string[]; notRead: string[]; noFit: string | null; fits: string[];
  prototype: { email: string; text: string; by: "model" | "stand-in"; findings: Finding[] };
  read: { by: string | null; modelProblem: string | null; added: number; refused: string[]; modelNoteHeld: string | null };
  shownToWriter: Record<string, string>; send: Send | null; events: { at: string; text: string }[];
};
export type Partner = { id: string; name: string; offers: string; minAge: number; maxAge: number; counties: string[]; required: string[]; optional: string[] };
export type Desk = { model: boolean; counties: string[]; kinds: Record<string, string>; partners: Partner[]; requests: View[] };

const newId = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, "0")).join("");

function visitor(): string {
  const w = window as unknown as { visitorId?: string };
  if (w.visitorId) return w.visitorId;
  try {
    const id = localStorage.getItem("visitor") ?? newId();
    localStorage.setItem("visitor", id);
    return (w.visitorId = id);
  } catch {
    return (w.visitorId = newId());
  }
}

export class Refused extends Error {}

export async function call<T>(path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch("/api/" + path, {
      method: body === undefined ? "GET" : "POST",
      headers: { "X-Visitor": visitor(), "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: AbortSignal.timeout(60_000),
    });
  } catch {
    throw new Refused("The server did not answer. Your last step may not have been taken. Try again in a moment.");
  }
  const json = await response.json().catch(() => null);
  if (!response.ok || json === null) throw new Refused(json?.message ?? "The server gave an answer this page cannot read. Try again.");
  return json as T;
}
