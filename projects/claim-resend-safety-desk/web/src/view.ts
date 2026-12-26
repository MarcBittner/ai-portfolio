import type { Action, Decision } from "./api";

export const ORDER: Action[] = ["ask", "send", "correct", "wait", "fix", "person", "done"];
export const NAMES: Record<Action, { name: string; hint: string }> = {
  ask: { name: "Ask first", hint: "No answer came back. The payer may have these claims, so they stay here until the clearinghouse is asked." },
  send: { name: "Safe to send", hint: "The payer does not have these claims. They go out as new claims (frequency 1)." },
  correct: { name: "Send as correction", hint: "The payer has these claims, and they were changed since. They go out as corrections (frequency 7) of the claim number that the payer gave." },
  wait: { name: "Wait", hint: "The clearinghouse has not had these files long enough for a final answer. Ask again later." },
  fix: { name: "Fix first", hint: "These claims have a fault to put right before they go out." },
  person: { name: "Decide by hand", hint: "No rule can settle these claims." },
  done: { name: "With the payer", hint: "The payer accepted these claims. Sending them again as new claims would make duplicates." },
};

type Row = { charge: string; decision: Decision };

export const dollars = (rows: Row[]) => "$" + Math.round(rows.reduce((n, r) => n + Number(r.charge), 0)).toLocaleString("en-US");
export const count = (n: number, one: string) => `${n.toLocaleString("en-US")} ${n === 1 ? one : one + "s"}`;

/** Nearest filing limit first, and the larger amount first where the limit is the same. */
export function sorted<T extends Row>(rows: T[], action: Action): T[] {
  return rows.filter((r) => r.decision.action === action).sort((a, b) => (a.decision.left ?? 1e6) - (b.decision.left ?? 1e6) || Number(b.charge) - Number(a.charge));
}

export function title(rows: Row[]): string {
  const n = (...a: Action[]) => rows.filter((r) => a.includes(r.decision.action)).length;
  if (n("ask")) return `${count(n("ask"), "claim")} got no answer. Which may go again?`;
  if (n("send", "correct")) return `${count(n("send", "correct"), "claim")} can go out without making a duplicate.`;
  if (n("wait")) return `${count(n("wait"), "claim")} may still be in a queue. Ask again later.`;
  if (n("fix", "person")) return `${count(n("fix", "person"), "claim")} left to work by hand.`;
  return "Every claim is with the payer.";
}

/** The group to open after a step: the one that the next step is about. */
export const next = (rows: Row[]): Action => ORDER.find((a) => rows.some((r) => r.decision.action === a)) ?? "done";

export function limit(d: Decision): { text: string; near: boolean } {
  if (d.left === null) return { text: "no limit given", near: false };
  if (d.left < 0) return { text: "filing limit passed", near: true };
  return { text: d.left === 0 ? "last day to file" : `${count(d.left, "day")} to file`, near: d.left <= 7 };
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const when = (iso: string) => `${MONTHS[Number(iso.slice(5, 7)) - 1]} ${Number(iso.slice(8, 10))}, ${iso.slice(11, 16)}`;

/** Two pasted dates and a zone would change the hour, so the text is only checked for its form. */
export const stamp = (text: string): string | null => {
  const m = /^(\d{4}-\d\d-\d\d)[ T](\d\d:\d\d)$/.exec(text.trim());
  return m ? `${m[1]}T${m[2]}` : null;
};
