import type { MeasuredChange, Measurement } from "../engine/measure.ts";
import { readStryker } from "./stryker.ts";

export interface Pair {
  ours: MeasuredChange;
  theirs: MeasuredChange;
  agree: boolean;
}

const plain = (text: string) => text.replace(/[\s_()]/g, "").replaceAll("'", '"');
const caught = (change: MeasuredChange) => change.result === "caught" || change.result === "timed out";

/** Pairs changes at the same place with the same text. Two kinds differ in form: a state name (we take another state, Stryker an empty text) and an early return (Stryker empties the block). */
export function compare(ours: Measurement, report: string): { pairs: Pair[]; oursAlone: number; theirsAlone: number } {
  const theirs = readStryker(report).changes;
  const used = new Set<MeasuredChange>();
  const pairs = ours.changes.flatMap((change) => {
    const twin = theirs.find((other) => {
      if (used.has(other) || other.file !== change.file) return false;
      if (change.kind === "early return") return other.before.startsWith("{") && other.start < change.start && other.end > change.end && other.before.slice(1, -1).trim() === change.before;
      if (other.start !== change.start || other.end !== change.end) return false;
      return change.kind === "state name" ? other.after === '""' : plain(other.after) === plain(change.after);
    });
    if (!twin) return [];
    used.add(twin);
    return [{ ours: change, theirs: twin, agree: caught(change) === caught(twin) }];
  });
  return { pairs, oursAlone: ours.changes.length - pairs.length, theirsAlone: theirs.length - pairs.length };
}
