import type { Decision, Draft, Outgoing, Partner, Person, Review } from "./api";

const COUNT = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"];
export const count = (n: number) => COUNT[n] ?? String(n);
const cap = (s: string) => s[0].toUpperCase() + s.slice(1);

/** The sentence at the top: what the assistant wanted, and what the gate made of it. */
export function summary(review: Review, person: Person): { title: string; text: string; tone: "stop" | "ask" | "go" } {
  if (review.safety.stop) {
    return { tone: "stop", title: `${person.name} may be in danger. Nothing goes out, a person is paged.`,
      text: `The message sounds like: ${review.safety.words.join(", ")}. The assistant's draft is on hold, whatever it says.` };
  }
  const refer = review.decisions.filter((d) => d.tool === "refer");
  const asked = refer.reduce((n, d) => n + d.fields.filter((f) => !f.reason.startsWith("The assistant left")).length, 0);
  const leaves = refer.reduce((n, d) => n + Object.keys(d.payload).length, 0);
  const text = review.decisions.find((d) => d.tool === "text_person");
  const rest = [
    text?.status === "stopped" ? "Its text message is stopped." : text?.cutText ? "Its text message is rewritten." : "",
    review.forgotten.length ? `It forgot the request for ${review.forgotten.join(" and ")}.` : "",
  ].filter(Boolean).join(" ");
  if (!refer.length) return { tone: "ask", title: "The assistant drafted no referral.", text: rest || "Read the message yourself." };
  return { tone: leaves ? "go" : "ask",
    title: `The assistant wanted to share ${count(asked)} facts about ${person.name}. ${leaves ? `${cap(count(leaves))} may leave.` : "None may leave yet."}`, text: rest };
}

export const STATUS: Record<Decision["status"], string> = {
  approve: "Needs your approval", ready: "May go", wait: "Waits for morning", consent: "Ask first", missing: "Incomplete", stopped: "Stopped",
};
export const SENT: Record<Outgoing["status"], string> = {
  waiting: "Waiting", unsure: "No answer yet", delivered: "Delivered", stopped: "Not sent", recall: "Call: have it deleted", call: "Call the partner", closed: "Closed",
};

export function withReferral(draft: Draft, partner: Partner): Draft {
  return { actions: [...draft.actions, { tool: "refer", partner: partner.id, fields: {}, note: null }] };
}

/** Times come without a zone, because the sample has its own clock. */
export function time(at: string): string {
  const d = new Date(`${at.slice(0, 10)}T00:00:00Z`);
  return `${d.toLocaleDateString("en-US", { weekday: "short", timeZone: "UTC" })} ${at.slice(11, 16)}`;
}
export const day = (at: string) => new Date(`${at}T00:00:00Z`).toLocaleDateString("en-US", { month: "long", day: "numeric", year: "numeric", timeZone: "UTC" });

export function readDraft(text: string): Draft {
  let value: unknown;
  try { value = JSON.parse(text); } catch (e) { throw new Error(`This is not valid JSON: ${(e as Error).message}`); }
  if (!value || !Array.isArray((value as Draft).actions)) throw new Error('The draft needs a list called "actions".');
  return value as Draft;
}

/** The outbox row of this same card, unless it ended in a way that a staff member may send it again. */
export function inOutbox(outbox: Outgoing[], personId: string, d: Decision): Outgoing | undefined {
  const same = (a: Record<string, string>, b: Record<string, string>) =>
    Object.keys(a).length === Object.keys(b).length && Object.entries(a).every(([k, v]) => b[k] === v);
  return outbox.find((r) => r.kind !== "alert" && r.personId === personId && r.partner === d.partner && same(r.payload, d.payload)
    && ["waiting", "unsure", "delivered"].includes(r.status));
}
