import type { Decision, Evidence, Incident, Read, Settings, Stream } from "./types";

const RISK = 0.05;

/** Chance of seeing at most e serious errors in n letters when the true share is p. Summed as logs so large n does not underflow. */
function atMost(e: number, n: number, p: number): number {
  if (p <= 0) return 1;
  if (p >= 1) return e >= n ? 1 : 0;
  let log = n * Math.log1p(-p);
  let sum = Math.exp(log);
  for (let k = 1; k <= e; k++) {
    log += Math.log((n - k + 1) / k) + Math.log(p) - Math.log1p(-p);
    sum += Math.exp(log);
  }
  return Math.min(1, sum);
}

function solve(tooLow: (p: number) => boolean): number {
  let [a, b] = [0, 1];
  for (let i = 0; i < 60; i++) {
    const m = (a + b) / 2;
    if (tooLow(m)) a = m; else b = m;
  }
  return b;
}

/** Highest share of wrong letters that still fits the log with 95% confidence (Clopper-Pearson, one-sided). */
export const upperBound = (e: number, n: number): number => (n === 0 || e >= n ? 1 : solve((p) => atMost(e, n, p) > RISK));
export const lowerBound = (e: number, n: number): number => (n === 0 || e === 0 ? 0 : solve((p) => 1 - atMost(e - 1, n, p) < RISK));

export function cleanReadsNeeded(e: number, n: number, limit: number): number {
  if (upperBound(e, n) <= limit) return 0;
  let [low, high] = [n, Math.max(n, 32)];
  while (upperBound(e, high) > limit) [low, high] = [high, high * 2];
  while (high - low > 1) {
    const m = Math.floor((low + high) / 2);
    if (upperBound(e, m) <= limit) high = m; else low = m;
  }
  return high - n;
}

/** A sample this large finds a fault that hits 1 letter in 10 with 95% certainty. */
export const spotSample = (volume: number): number => Math.min(volume, Math.ceil(Math.log(RISK) / Math.log(0.9)));

export function evidenceOf(stream: Stream, reads: Read[]): Evidence {
  const e: Evidence = { counted: 0, serious: 0, oldVersion: 0, unqualified: 0, worst: 1, best: 0 };
  for (const r of reads) {
    if (r.stream !== stream.id) continue;
    if (r.version !== stream.version) e.oldVersion += r.letters;
    else {
      // An error is an error whoever found it. A clean read counts only from someone tested in the language.
      const counted = r.qualified ? r.letters : r.serious;
      e.counted += counted;
      e.serious += r.serious;
      e.unqualified += r.letters - counted;
    }
  }
  e.worst = upperBound(e.serious, e.counted);
  e.best = lowerBound(e.serious, e.counted);
  return e;
}

export const percent = (p: number): string => `${(100 * p).toFixed(1).replace(/\.0$/, "")}%`;
const plural = (n: number, one: string) => `${n.toLocaleString("en-US")} ${one}${n === 1 ? "" : "s"}`;

export function decide(stream: Stream, reads: Read[], settings: Settings, incidents: Incident[]): Decision {
  const evidence = evidenceOf(stream, reads);
  const { counted, serious, oldVersion, unqualified, worst, best } = evidence;
  const base = { stream, evidence, missing: null, sample: spotSample(stream.volume) };
  if (incidents.some((i) => i.stream === stream.id)) {
    return { ...base, verdict: "stopped", reason: "A serious error reached a resident. AI drafts are off until the sent letters are re-read and a fix is recorded." };
  }
  if (best > settings.stop) {
    return { ...base, verdict: "hand", reason: `${serious} of ${counted} drafts had a serious error. At least ${percent(best)} are wrong, above your stop line of ${percent(settings.stop)}.` };
  }
  if (stream.stakes === "rights") {
    return { ...base, verdict: "read", reason: "It decides about benefits. A qualified person reads each one, however good the log is." };
  }
  const limit = settings.limits[stream.stakes];
  const missing = cleanReadsNeeded(serious, counted, limit);
  if (!missing) {
    return { ...base, verdict: "spot", missing, reason: `${plural(serious, "serious error")} in ${plural(counted, "letter")} read. At most ${percent(worst)} are wrong, within your limit of ${percent(limit)}.` };
  }
  let reason = counted ? `${plural(serious, "serious error")} in ${plural(counted, "letter")} read: up to ${percent(worst)} could be wrong, your limit is ${percent(limit)}.`
    : "Nobody qualified has read drafts of this version yet.";
  if (oldVersion) reason += ` ${plural(oldVersion, "read")} of an earlier version no longer count${oldVersion === 1 ? "s" : ""}.`;
  if (unqualified) reason += ` ${plural(unqualified, "read")} by someone without a language test ${unqualified === 1 ? "does" : "do"} not count.`;
  return { ...base, verdict: "read", missing, reason };
}
