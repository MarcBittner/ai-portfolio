import type { Call, Checked, Ran } from "./api";

export const WORD: Record<Call, string> = { raises: "raises support", lowers: "lowers support", unclear: "not shown" };

export const CHECKS = [
  { key: "reference", name: "Same numbers as the research notebook", why: "Same draws through both, compared lift by lift." },
  { key: "workers", name: "Same result with 1 and 3 workers", why: "The fingerprint covers each lift and interval, to the last bit." },
  { key: "killed", name: "Same result when a worker is killed", why: "One worker process gets a kill signal in the middle of the job." },
  { key: "false", name: "Few false winners", why: "100 tests in which no video had an effect. Few of them may get a call." },
] as const;

export const signed = (n: number) => `${n < 0 ? "-" : "+"}${Math.abs(n).toFixed(1)}`;
export const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

/** What the release would do to the answers people read. */
export function consequence(done: Checked): string {
  if (done.flips.length) return `It would change ${plural(done.flips.length, "call")} in this test.`;
  if (done.shift > 0.05) return `No call changes in this test, but lifts move by up to ${done.shift.toFixed(1)} points.`;
  return done.ok ? "Every call in this test stays the same." : "No call changes in this test. On a closer result, one could.";
}

/** Runs of one build belong together: same fingerprint, same answer. */
export function sameAsFirst(runs: Ran[], index: number): boolean | undefined {
  const first = runs.findIndex((r) => r.build === runs[index].build);
  return first === index ? undefined : runs[first].digest === runs[index].digest;
}
