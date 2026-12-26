import type { Call, Checked, Ran } from "./api";

export const WORD: Record<Call, string> = { raises: "raises support", lowers: "lowers support", unclear: "not shown" };

export const CHECKS = [
  { key: "reference", name: "Same numbers as the research notebook", why: "The notebook is slow but trusted. Both get the same random draws, and each lift is compared." },
  { key: "workers", name: "Same result with 1 and 3 workers", why: "The fingerprint is a short code made from each lift and interval. If one digit differs, it differs." },
  { key: "killed", name: "Same result when a worker is killed", why: "One worker process gets a kill signal in the middle of the job." },
  { key: "false", name: "Few false winners", why: "100 tests in which no video had an effect. A call there is a false winner." },
] as const;

export const signed = (n: number) => `${n < 0 ? "-" : "+"}${Math.abs(n).toFixed(1)}`;
export const ms = (seconds: number) => `${(seconds * 1000).toFixed(seconds < 0.01 ? 1 : 0)} ms`;
export const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

/** What the release would do to the answers people read. */
export function consequence(done: Checked): string {
  if (done.flips.length) return `It would change ${plural(done.flips.length, "call")} in this test.`;
  if (done.shift > 0.05) return `No call changes in this test, but lifts move by up to ${done.shift.toFixed(1)} points.`;
  if (done.moved >= 0.01) return `No call changes in this test, but interval ends move by up to ${done.moved.toFixed(2)} points.`;
  return done.ok ? "Every call in this test stays the same." : "No call changes in this test. On a closer result, one could.";
}

/** Runs of one build belong together: same fingerprint, same answer. */
export function sameAsFirst(runs: Ran[], index: number): boolean | undefined {
  const first = runs.findIndex((r) => r.build === runs[index].build);
  return first === index ? undefined : runs[first].digest === runs[index].digest;
}
