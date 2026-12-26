import type { Board, Trade } from "./api.ts";

export const count = (n: number, one: string, many = `${one}s`) => `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;
export const percent = (x: number) => (x > 0 && x < 0.01 ? "under 1%" : x > 0.99 && x < 1 ? "over 99%" : `${Math.round(x * 100)}%`);
const sum = (b: Board, f: (t: Trade) => number) => b.trades.reduce((n, t) => n + f(t), 0);

export const numbers = (b: Board) => ({
  due: sum(b, (t) => t.due), wave: sum(b, (t) => t.wave), fill: sum(b, (t) => t.fill), line: sum(b, (t) => t.line),
  short: sum(b, (t) => Math.max(0, t.short - t.line)), yes: sum(b, (t) => t.all.yes), turned: sum(b, (t) => t.all.turned_away),
  booked: b.visits.filter((v) => v.by).length, texted: b.talks.length,
});

const owed = (b: Board) => b.talks.filter((t) => ["moved", "offered", "line"].includes(t.status)).length;

export function headline(b: Board): string {
  const n = numbers(b);
  if (b.pending) return `${count(n.texted - b.talks.filter((t) => t.closed).length, "text is", "texts are")} out. The agent waits for the answers.`;
  if (b.can_answer) return `${count(owed(b), "homeowner waits", "homeowners wait")} for a time, and a visit is open again.`;
  if (n.line) return `${count(n.line, "homeowner")} said yes, and there is no visit for ${n.line === 1 ? "this one" : "them"}.`;
  if (n.short) return `${count(n.short, "homeowner was", "homeowners were")} promised a visit that is gone.`;
  if (!n.fill) return n.texted ? "The week is full. The agent texts nobody else." : "No visit is open. The agent texts nobody.";
  const open = `${count(n.fill, "visit is", "visits are")} ${b.waves ? "still open" : "open"}`;
  if (!n.due) return `${open}, and nobody is left to text.`;
  if (!n.wave) return `${open}, but one more text would pass your limit.`;
  return b.waves ? `${open}. Text ${n.wave} more now.` : n.wave < n.due ? `${open} and ${count(n.due, "homeowner is", "homeowners are")} due. Text ${n.wave} now, not all ${n.due.toLocaleString("en-US")}.`
    : `${open}. All ${count(n.due, "homeowner")} who are due can be texted now.`;
}

export function answer(b: Board): string {
  const n = numbers(b);
  if (b.pending) return "Nothing more goes out until they are in. Whoever stays silent then counts as a no.";
  if (b.can_answer) return "The agent asks them before it texts anyone new.";
  if (n.line) return "More said yes than the week can hold. They are on the waiting list, and the agent offers them the next visit that opens before it texts anyone new.";
  if (spareFor(b)) return "The agent may not give away a visit that is kept for emergencies. You may. Otherwise someone from the office should call.";
  if (n.short) return "The agent has no other time to offer. Someone from the office should call.";
  if (!n.fill) return n.texted ? `${count(n.booked, "homeowner is", "homeowners are")} booked after ${count(n.texted, "text")}. ${count(n.due, "homeowner")} can wait for a week with open visits.` : "Open a visit, or keep fewer for emergencies.";
  if (!n.due) return "Loosen a rule below, or add customers in the tables.";
  if (!n.wave) return `If all ${n.due} got a text, about ${Math.round(n.yes)} would say yes. Raise the limit below, or leave the visits open for calls.`;
  return `If all ${n.due} get a text, about ${Math.round(n.yes)} say yes, and about ${Math.round(n.turned)} of them hear that the week is full.`;
}

/** A trade that owes a homeowner a visit and still has one kept for emergencies. */
export const spareFor = (b: Board): Trade | undefined => b.pending ? undefined : b.trades.find((t) => t.keep > 0 && t.short > t.line
  && b.visits.some((v) => v.trade === t.trade && !v.by && !v.out));

export const RESULT: Record<string, string> = {
  booked: "Booked", offered: "Offered times", moved: "Needs a new time", line: "Waiting list", person: "For a person", handled: "Office has called", stopped: "No more texts", no: "Said no", texted: "No answer",
};
const RANK = ["moved", "line", "person", "offered", "booked", "stopped", "no", "handled", "texted"];
export const sortTalks = <T extends { urgent: boolean; status: string; wave: number }>(talks: T[]) =>
  [...talks].sort((a, b) => Number(b.urgent) - Number(a.urgent) || RANK.indexOf(a.status) - RANK.indexOf(b.status) || b.wave - a.wave);

export function swap(order: string[], at: number, by: number): string[] {
  const to = at + by;
  if (to < 0 || to >= order.length) return order;
  const out = [...order];
  [out[at], out[to]] = [out[to], out[at]];
  return out;
}
