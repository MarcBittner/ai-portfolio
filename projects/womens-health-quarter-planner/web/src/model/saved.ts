import { sample } from "./sample";
import { fromText, toText } from "./table";
import type { Move, Quarter } from "./types";

export type Saved = { quarter: Quarter; moves: Move[]; heard: string[]; adopted: boolean };
type Box = Pick<Storage, "getItem" | "setItem">;

const KEY = "quarter-planner-1";
export const start = (): Saved => ({ quarter: sample(), moves: [], heard: [], adopted: false });

const KINDS = ["stop", "narrow", "first", "agents", "people"];
const isMove = (m: unknown) => typeof m === "object" && m !== null && KINDS.includes((m as Move).kind);
const between = (v: unknown, min: number, max: number) => typeof v === "number" && v >= min && v <= max;

/** The visitor's last state, or the sample when nothing readable was kept. */
export function load(box: Box | null): Saved {
  try {
    const s = JSON.parse(box!.getItem(KEY)!) as Saved;
    const q = s.quarter;
    const ok = between(q.weeks, 1, 26) && between(q.overrun, 0, 100) && between(q.maxMoves, 0, 3)
      && Array.isArray(s.moves) && Array.isArray(s.heard);
    const read = ok ? fromText(toText(q), q).quarter : null;
    return read ? { quarter: read, moves: s.moves.filter(isMove), heard: s.heard, adopted: s.adopted === true } : start();
  } catch {
    return start();
  }
}

export function save(box: Box | null, s: Saved): void {
  try { box?.setItem(KEY, JSON.stringify(s)); } catch { /* a full or blocked store only costs the memory */ }
}
