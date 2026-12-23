/** What builders ran, copied and hit, turned into notes for the product and engineering teams. */
import { Kind } from "./connection.js";
import { RECIPES } from "./recipes.js";

export interface Tally { runs: number; copies: number; expired: number; rate_limited: number; reconnect: number }

export const zero = (): Tally => ({ runs: 0, copies: 0, expired: 0, rate_limited: 0, reconnect: 0 });

/** Invented history so the board is not empty on first load. */
export const SEED: Record<string, Tally> = {
  "bugs-to-chat": { runs: 64, copies: 22, expired: 9, rate_limited: 4, reconnect: 1 },
  "ticket-brief": { runs: 41, copies: 19, expired: 6, rate_limited: 2, reconnect: 7 },
  "renewal-note": { runs: 18, copies: 3, expired: 2, rate_limited: 1, reconnect: 0 },
};
export const SEED_ASKS = ["Create a calendar invite from a ticket", "Sync new CRM accounts into a spreadsheet", "Create a calendar invite from a ticket"];

export function bump(t: Tally, kind: Kind): void {
  if (kind === "expired" || kind === "rate_limited" || kind === "reconnect") t[kind]++;
}

export function board(own: Record<string, Tally>) {
  return RECIPES.map((r) => {
    const a = SEED[r.id], b = own[r.id] ?? zero();
    const t = Object.fromEntries((Object.keys(a) as (keyof Tally)[]).map((k) => [k, a[k] + b[k]])) as unknown as Tally;
    return { id: r.id, title: r.title, ...t, copyRate: Math.round((100 * t.copies) / Math.max(1, t.runs)) };
  });
}

export function notes(own: Record<string, Tally>, asks: string[]): string[] {
  const rows = board(own);
  const top = <K extends "copyRate" | "reconnect" | "expired">(k: K) => [...rows].sort((a, b) => b[k] - a[k])[0];
  const counts = new Map<string, number>();
  for (const a of [...SEED_ASKS, ...asks]) counts.set(a, (counts.get(a) ?? 0) + 1);
  const [ask, n] = [...counts].sort((a, b) => b[1] - a[1])[0];
  const best = top("copyRate"), lost = top("reconnect"), exp = top("expired");
  return [
    `Make more of "${best.title}": ${best.copyRate}% of its runs end with the code copied.`,
    `Engineering: "${lost.title}" stopped ${lost.reconnect} times because access was removed. Builders need a ready-made reconnect link.`,
    `Docs: expired tokens hit "${exp.title}" ${exp.expired} times. Say up front that refresh is handled.`,
    `Product: most requested use case with no recipe is "${ask}" (${n} asks).`,
  ];
}
