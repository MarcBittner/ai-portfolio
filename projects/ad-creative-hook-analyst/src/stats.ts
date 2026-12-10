import type { Ad } from "./data.ts";
import { HOOKS, HOOK_LABEL, type Tag } from "./taxonomy.ts";

export const MIN_ADS = 4;
export const MIN_SPEND = 2000;
const RESAMPLES = 2000;

export type Verdict = "winning" | "losing" | "no clear difference" | "not enough data";

export interface HookStat {
  hook: Tag;
  label: string;
  ads: number;
  spend: number;
  hookRate: number;
  ctr: number;
  roas: number;
  low: number;
  high: number;
  verdict: Verdict;
  adIds: string[];
}

const sum = (ads: Ad[], k: "spend" | "impressions" | "views3s" | "clicks" | "revenue") => ads.reduce((t, a) => t + a[k], 0);
const roas = (ads: Ad[]) => sum(ads, "revenue") / Math.max(1, sum(ads, "spend"));
const round = (n: number, d = 2) => Math.round(n * 10 ** d) / 10 ** d;

// Resamples whole ads, not impressions: ads differ far more from each other than impressions within one ad.
function liftInterval(mine: Ad[], rest: Ad[]): [number, number] {
  let seed = 7;
  const next = () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296;
  const draw = (xs: Ad[]) => xs.map(() => xs[Math.floor(next() * xs.length)]!);
  const diffs = Array.from({ length: RESAMPLES }, () => roas(draw(mine)) - roas(draw(rest))).sort((a, b) => a - b);
  return [diffs[Math.floor(RESAMPLES * 0.05)]!, diffs[Math.floor(RESAMPLES * 0.95)]!];
}

export function hookStats(ads: Ad[], tags: Map<string, Tag>): HookStat[] {
  const out: HookStat[] = [];
  for (const hook of [...HOOKS, "unclear" as const]) {
    const mine = ads.filter((a) => tags.get(a.id) === hook);
    if (!mine.length) continue;
    const rest = ads.filter((a) => tags.get(a.id) !== hook);
    const enough = hook !== "unclear" && mine.length >= MIN_ADS && sum(mine, "spend") >= MIN_SPEND && rest.length > 0;
    const [low, high] = enough ? liftInterval(mine, rest) : [0, 0];
    out.push({
      hook,
      label: HOOK_LABEL[hook],
      ads: mine.length,
      spend: sum(mine, "spend"),
      hookRate: round((100 * sum(mine, "views3s")) / Math.max(1, sum(mine, "impressions")), 1),
      ctr: round((100 * sum(mine, "clicks")) / Math.max(1, sum(mine, "impressions")), 2),
      roas: round(roas(mine)),
      low: round(low),
      high: round(high),
      verdict: !enough ? "not enough data" : low > 0 ? "winning" : high < 0 ? "losing" : "no clear difference",
      adIds: mine.map((a) => a.id),
    });
  }
  return out.sort((a, b) => Number(a.verdict === "not enough data") - Number(b.verdict === "not enough data") || b.roas - a.roas);
}
