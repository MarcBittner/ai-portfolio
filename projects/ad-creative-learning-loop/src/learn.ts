import { BRAND, HOOKS, type ChannelId } from "./brand.ts";
import { METRIC, type Result } from "./simulate.ts";
import { citesProof, type Variant } from "./variant.ts";

export type Feature = "hook" | "asset" | "proof";
export type LessonStatus = "proposed" | "approved" | "rejected";

export interface Lesson {
  id: string;
  channel: ChannelId;
  feature: Feature;
  value: string;
  direction: "do" | "avoid";
  lift: number;
  n: number;
  nRest: number;
  text: string;
  status: LessonStatus;
}

export interface Observed {
  variant: Variant;
  result: Result;
}

export const MIN_N = 2;
export const MIN_LIFT = 1.2;

export function featureValue(v: Variant, f: Feature): string {
  if (f === "hook") return v.hook;
  if (f === "asset") return BRAND.assets.find((a) => a.id === v.asset)?.kind ?? "unknown";
  return citesProof(v.text) ? "yes" : "no";
}

function label(f: Feature, value: string): string {
  if (f === "hook") return `${HOOKS.find((h) => h.id === value)?.label ?? value} hooks`;
  if (f === "asset") return `${value.replace("_", " ")} footage`;
  return value === "yes" ? "Lines that cite the rating or a review" : "Lines with no rating or review";
}

const mean = (xs: number[]) => xs.reduce((a, b) => a + b, 0) / xs.length;

function median(xs: number[]): number {
  const s = [...xs].sort((a, b) => a - b);
  const m = Math.floor(s.length / 2);
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}

// Ads, not impressions, are the unit: an ad-level effect is what the next batch can act on.
export function findLessons(channelId: ChannelId, data: Observed[]): Omit<Lesson, "status">[] {
  const obs = data.filter((o) => o.variant.channel === channelId);
  const out: Omit<Lesson, "status">[] = [];
  for (const f of ["hook", "asset", "proof"] as Feature[]) {
    if (f === "proof" && channelId !== "paid_social") continue;
    if (f === "asset" && channelId === "email") continue;
    const values = [...new Set(obs.map((o) => featureValue(o.variant, f)))];
    for (const value of values) {
      const inG = obs.filter((o) => featureValue(o.variant, f) === value).map((o) => o.result.rate);
      const rest = obs.filter((o) => featureValue(o.variant, f) !== value).map((o) => o.result.rate);
      if (inG.length < MIN_N || rest.length < MIN_N) continue;
      const lift = mean(inG) / mean(rest);
      const mid = median(rest);
      let direction: "do" | "avoid" | null = null;
      if (lift >= MIN_LIFT && inG.every((x) => x > mid)) direction = "do";
      else if (lift <= 1 / MIN_LIFT && inG.every((x) => x < mid)) direction = "avoid";
      if (!direction) continue;
      const shown = Math.round(lift * 100) / 100;
      const early = inG.length < 4 ? ", early read" : "";
      out.push({
        id: `${channelId}:${f}:${value}`,
        channel: channelId,
        feature: f,
        value,
        direction,
        lift: shown,
        n: inG.length,
        nRest: rest.length,
        text: `${direction === "do" ? "Use more" : "Use less"}: ${label(f, value)} got ${shown}x the ${METRIC[channelId].rate} of the other ads (${inG.length} ads vs ${rest.length}${early}).`,
      });
    }
  }
  return out;
}

export function mergeLessons(existing: Lesson[], found: Omit<Lesson, "status">[]): Lesson[] {
  const byId = new Map(existing.map((l) => [l.id, l]));
  for (const f of found) {
    const prev = byId.get(f.id);
    if (prev && prev.direction === f.direction) byId.set(f.id, { ...f, status: prev.status });
    else byId.set(f.id, { ...f, status: "proposed" });
  }
  return [...byId.values()];
}
