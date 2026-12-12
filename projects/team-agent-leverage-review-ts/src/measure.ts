import { Rng, crc32, fsum, median, round1 } from "./rng.js";
import type { Measure, Pr, Verdict } from "./types.js";

export const MIN_ARM = 6;
const RESAMPLES = 600;

export const VERDICTS: Record<Verdict, string> = {
  SAVES: "Assisted work is measurably faster, and the saving survives rework.",
  REWORK_OFFSET: "Assisted PRs merge faster, but follow-up fixes cancel the saving.",
  NO_CHANGE: "No clear time difference between assisted and plain PRs.",
  TOO_LITTLE: "Not enough PRs in one arm to say anything. No verdict.",
};

const adjusted = (p: Pr) => p.cycle_h + p.fix_h;
const pct = (ratio: number) => Math.round((1 - ratio) * 100);
const share = (xs: Pr[], f: (p: Pr) => boolean) => xs.filter(f).length / xs.length;

function ratioCi(assisted: number[], plain: number[], rng: Rng): [number, number, number] {
  const point = median(assisted) / median(plain);
  const out: number[] = [];
  for (let i = 0; i < RESAMPLES; i++) {
    out.push(median(rng.choices(assisted, assisted.length)) / median(rng.choices(plain, plain.length)));
  }
  out.sort((a, b) => a - b);
  return [point, out[Math.floor(0.025 * RESAMPLES)], out[Math.floor(0.975 * RESAMPLES) - 1]];
}

export function measure(uid: string, prs: Pr[], claimedPct: number): Measure {
  const mine = prs.filter((p) => p.uid === uid);
  const a = mine.filter((p) => p.assisted);
  const b = mine.filter((p) => !p.assisted);
  const res = { uid, n: mine.length, n_assisted: a.length, n_plain: b.length, claimed_pct: claimedPct };
  if (a.length < MIN_ARM || b.length < MIN_ARM) {
    return { ...res, verdict: "TOO_LITTLE", reason: VERDICTS.TOO_LITTLE };
  }
  const rng = new Rng(crc32(uid));
  const [raw, , rawHi] = ratioCi(a.map((p) => p.cycle_h), b.map((p) => p.cycle_h), rng);
  const [adj, adjLo, adjHi] = ratioCi(a.map(adjusted), b.map(adjusted), rng);
  const verdict: Verdict = adjHi < 1 ? "SAVES" : rawHi < 1 ? "REWORK_OFFSET" : "NO_CHANGE";
  const testsA = share(a, (p) => p.tests_added);
  const testsB = share(b, (p) => p.tests_added);
  return {
    ...res,
    verdict,
    reason: VERDICTS[verdict],
    median_assisted_h: round1(median(a.map((p) => p.cycle_h))),
    median_plain_h: round1(median(b.map((p) => p.cycle_h))),
    raw_saving_pct: pct(raw),
    adjusted_saving_pct: pct(adj),
    adjusted_ci_pct: [pct(adjHi), pct(adjLo)],
    fix_rate_assisted_pct: Math.round(share(a, (p) => p.fix_h > 0) * 100),
    fix_rate_plain_pct: Math.round(share(b, (p) => p.fix_h > 0) * 100),
    tests_assisted_pct: Math.round(testsA * 100),
    tests_plain_pct: Math.round(testsB * 100),
    tests_dropping: testsB - testsA >= 0.25,
    claim_gap_pct: claimedPct - pct(adj),
    claim_holds: claimedPct <= pct(adjLo),
  };
}

export function teamTotal(rows: Measure[]) {
  const ok = rows.filter((r) => r.verdict !== "TOO_LITTLE");
  const hours = fsum(
    ok
      .filter((r) => r.verdict === "SAVES")
      .map((r) => (r.median_plain_h! - r.median_assisted_h!) * r.n_assisted),
  );
  const avg = (f: (r: Measure) => number) => (ok.length ? Math.round(fsum(ok.map(f)) / ok.length) : 0);
  return {
    engineers_measured: ok.length,
    engineers_abstained: rows.length - ok.length,
    claimed_avg_pct: avg((r) => r.claimed_pct),
    measured_avg_pct: avg((r) => r.adjusted_saving_pct!),
    saved_hours_where_proven: Math.round(hours),
  };
}
