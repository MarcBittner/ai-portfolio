export interface Trend { ratio: number; spread: number; pages: number }
export type Verdict = "met" | "short" | "none" | "worse" | "unreadable";
export interface Judgement { effect: number; adjusted: number; noise: number; verdict: Verdict }

const MIN_CLICKS = 50;
const MIN_PAGES = 3;
const PRIOR_RESULTS = 3;

const median = (list: number[]) => {
  const s = [...list].sort((a, b) => a - b);
  const m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
};

/** How pages nobody touched moved over the same weeks. Pairs are [clicks before, clicks after]. */
export function trend(untouched: [number, number][]): Trend {
  const ratios = untouched.filter(([a, b]) => a >= MIN_CLICKS && b >= MIN_CLICKS).map(([a, b]) => b / a);
  if (!ratios.length) return { ratio: 1, spread: 0, pages: 0 };
  const ratio = median(ratios);
  return { ratio, spread: (1.4826 * median(ratios.map((r) => Math.abs(r - ratio)))) / ratio, pages: ratios.length };
}

export function judge(before: number, after: number, forecast: { low: number; expected: number }, t: Trend): Judgement {
  const adjusted = after / t.ratio;
  const effect = adjusted - before;
  const noise = 2 * Math.sqrt(before + after / t.ratio ** 2 + (before * t.spread) ** 2);
  let verdict: Verdict;
  if (t.pages < MIN_PAGES) verdict = "unreadable";
  else if (Math.abs(effect) <= noise) verdict = forecast.expected < noise ? "unreadable" : "none";
  else if (effect < 0) verdict = "worse";
  else verdict = effect >= forecast.low ? "met" : "short";
  return { effect, adjusted, noise, verdict };
}

/** Results are shares of what was there to win. The starting rate weighs as much as three results. */
export function calibrate(rate: number, achieved: number[]): number {
  if (!achieved.length) return rate;
  const won = achieved.reduce((t, a) => t + Math.min(1, Math.max(0, a)), 0);
  return (rate * PRIOR_RESULTS + won) / (PRIOR_RESULTS + achieved.length);
}
