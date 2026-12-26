import type { Data } from "./rules";

/** started: on its way. unknown: no answer came, so it may have arrived. refused: the other side said no and stored nothing. */
export type Outcome = "started" | "unknown" | "delivered" | "refused";
export type Attempt = { seq: number; number: number; messageId: string; data: Data; outcome: Outcome };
/** number: keeps the highest message number. repeat: only skips a message it has seen before. */
export type Receiver = "number" | "repeat";
export type Check = { seq: number; number: number; data: Data };
export type State = "nothing" | "in_step" | "due" | "correction" | "open_risk";

export function same(a: Data, b: Data): boolean {
  const keys = Object.keys(a);
  return keys.length === Object.keys(b).length && keys.every((k) => a[k] === b[k]);
}

export function situation(x: { desired: Data; attempts: Attempt[]; receiver: Receiver; check: Check | null }): { state: State; wrong: string[] } {
  const { desired, attempts, receiver } = x;
  const settled = new Set(attempts.filter((a) => a.outcome === "delivered").map((a) => a.messageId));
  const last = attempts.filter((a) => a.outcome === "delivered").at(-1);
  const known = x.check && x.check.seq >= (last?.seq ?? 0) ? x.check : last;
  const holds: Data = known?.data ?? {};
  // A timed-out request can land at any later moment, so only an answer can take it off this list.
  const mayLand = attempts.filter(
    (a) => (a.outcome === "started" || a.outcome === "unknown") && !settled.has(a.messageId) && (receiver === "repeat" || a.number > (known?.number ?? 0)),
  );
  const extra = (d: Data) => Object.keys(d).filter((k) => !(k in desired));
  const certain = extra(holds);
  const possible = mayLand.flatMap((a) => extra(a.data));
  const wrong = [...new Set([...certain, ...possible])].sort();

  if (certain.length) return { state: "correction", wrong };
  if (possible.length) {
    const answered = !!last && same(last.data, desired) && last.number > Math.max(...mayLand.map((a) => a.number));
    return { state: receiver === "repeat" && answered ? "open_risk" : "correction", wrong };
  }
  if (!same(holds, desired) || mayLand.some((a) => a.number > (known?.number ?? 0) && !same(a.data, desired))) return { state: "due", wrong };
  if (!known && mayLand.length) return { state: "due", wrong };
  return { state: known ? "in_step" : "nothing", wrong };
}

export function nextMessage(desired: Data, attempts: Attempt[]): { repeat: true; number: number; messageId: string } | { repeat: false; number: number } {
  const last = attempts.at(-1);
  if (last && last.outcome !== "delivered" && same(last.data, desired)) return { repeat: true, number: last.number, messageId: last.messageId };
  return { repeat: false, number: Math.max(0, ...attempts.map((a) => a.number)) + 1 };
}
