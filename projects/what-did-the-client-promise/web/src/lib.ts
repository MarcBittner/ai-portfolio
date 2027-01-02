export type Answer = "heard" | "ad" | "partner";

export interface Proof {
  call_id: string; turn_no: number; minute: string; said_on: string;
  speaker: string; role: "coach" | "client"; exact: string;
}
export interface Entry { change: string; due: string | null; due_words: string | null; call_date: string; proofs: Proof[] }
export interface Promised {
  what: string; kind: string; state: string; word: string; note: string; moved: boolean;
  due: string | null; due_words: string | null; proofs: Proof[]; history: Entry[];
}
export interface LeftOut { what: string; reason: string; quote: string; quote_stands: boolean; proofs: Proof[] }
export interface Result {
  opening: string; promises: Promised[]; more: number; ask_her: (Entry & { what: string })[]; left_out: LeftOut[];
  covered_until: string; batch_loaded: boolean;
  read: { clients: string[]; turns: number; rows: number; sql: string[] };
}
export interface Counts {
  pairs: number; things: number; real: number; not_promised: number; unsupported_shown: string[]; missed: string[];
  asked_instead: string[]; wrong_change: unknown[]; left_out: number; left_out_quote_stands: number;
  kinds: Record<string, { of: number; shown: number }>;
}
export interface State { client: string; question: string; answers: Record<Answer, string>; counts: Counts | null }

export const KIND_NAMES: Record<string, string> = {
  nod: "Only a nod to the coach's idea",
  wish: "A wish",
  condition: "Only if something happens first",
  other_person: "Somebody else's promise",
  done: "Already done",
  question: "A question",
  negation: "Said they would not",
  not_listed: "A sentence we had not listed at all",
};

export function leftOutLine(count: number): string {
  return count === 0 ? "Nothing left out" : `${count} left out: nobody promised it`;
}

const things = (n: number) => `${n} ${n === 1 ? "thing" : "things"}`;

export function countLine(c: Counts): string {
  return (
    `On ${c.pairs} made-up pairs of calls kept aside: ${things(c.unsupported_shown.length)} shown that nobody ` +
    `promised, ${c.missed.length} of ${c.real} real promises missed, and ${c.left_out_quote_stands} of ${c.left_out} ` +
    `left out had a sentence that really is in the call.`
  );
}

/** The date of a due day as words: "by the eighteenth" shows as December 18. */
export function dayName(iso: string | null): string {
  if (!iso) return "no date";
  return new Date(`${iso}T12:00:00Z`).toLocaleDateString("en-US", { month: "long", day: "numeric", timeZone: "UTC" });
}

/** The sentences a line rests on: both of them when a promise was moved, dropped or asked for by the coach. */
export function restsOn(p: Promised): Proof[] {
  return p.history.flatMap((entry) => entry.proofs);
}
