export type Field = { key: string; label: string; value: string };
export type Item = {
  id: string; kind: "note" | "referral" | "update" | "correction"; name: string; reference: string; attempts: number;
  state: "send" | "wait" | "hold" | "stop" | "sending" | "sent" | "unknown" | "withdrawn";
  channel: string; to: string; was: string | null; sentAt: string | null;
  why: { text: string; quote: string | null }[]; fields: Field[]; withheld: { field: string; label: string; why: string }[];
};
export type Question = { id: string; kind: "unread" | "danger" | "phone_ok" | "email_ok"; quote: string; choices: { id: string; text: string }[] };
export type Desk = {
  clock: string; clockText: string; waiting: string | null; lastMessage: string | null; readBy: string; modelRejected: string[];
  wording: string; wordingBy: string; ready: number;
  limits: { text: string; quote: string; source: string; active: boolean }[];
  questions: Question[];
  agreement: { field: string; label: string; agreed: boolean }[];
  items: Item[];
  received: { receiver: string; reference: string; kind: string; channel: string; to: string; times: number; fields: Field[] }[];
  events: { at: string; text: string }[];
};

export const STATES: Record<Item["state"], string> = {
  send: "Can go now", wait: "Waits", hold: "Held", stop: "Stays here", sending: "Sending", sent: "Delivered", unknown: "Not known", withdrawn: "Taken back",
};

const count = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

export function summary(desk: Desk): string {
  if (desk.waiting) return "Nothing goes out while Rio's message is unread.";
  const n = (s: Item["state"]) => desk.items.filter((i) => i.state === s).length;
  const parts = [
    n("send") && `${n("send")} can go now`,
    n("wait") && count(n("wait"), "waits", "wait"),
    n("hold") && count(n("hold"), "is held", "are held"),
    n("stop") && count(n("stop"), "stays here", "stay here"),
    n("unknown") && `${n("unknown")} not known`,
    n("sent") && `${n("sent")} delivered`,
    n("withdrawn") && `${n("withdrawn")} taken back`,
  ].filter(Boolean);
  return parts.join(", ") + ".";
}

let visitor = "";
function visitorId(): string {
  if (visitor) return visitor;
  const fresh = Array.from(crypto.getRandomValues(new Uint8Array(12)), (b) => b.toString(16).padStart(2, "0")).join("");
  try {
    visitor = localStorage.getItem("safe-contact-visitor") ?? fresh;
    localStorage.setItem("safe-contact-visitor", visitor);
  } catch {
    visitor = fresh;
  }
  return visitor;
}

export class Refused extends Error {
  constructor(message: string, readonly problems: string[]) { super(message); }
}

export async function call<T = Desk>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(`/api${path}`, {
      method: body === undefined ? "GET" : "POST",
      headers: { "content-type": "application/json", "x-visitor": visitorId() },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: AbortSignal.timeout(20000),
    });
  } catch {
    throw new Refused("The app did not answer. Your last step may not have been taken. Press it again.", []);
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || !data) throw new Refused(data?.error ?? "The app could not do that. Try again.", data?.problems ?? []);
  return data as T;
}
