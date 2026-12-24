import type { Costs, FixId, FixInfo, Point } from "./types";

export function compact(n: number): string {
  const cut = (v: number) => String(Math.round(v * 10) / 10);
  if (n >= 999_950) return `${cut(n / 1_000_000)}M`;
  if (n >= 1000) return `${cut(n / 1000)}k`;
  return String(Math.round(n));
}

export const full = (n: number) => n.toLocaleString("en-US", { maximumFractionDigits: 1 });

export const dollars = (n: number) => `$${full(n)}`;

/** Round axis values from 0 to at least max. */
export function ticks(max: number, wanted = 4): number[] {
  if (max <= 0) return [0, 1];
  const raw = max / wanted;
  const unit = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * unit).find((s) => s >= raw)!;
  const out = [0];
  while (out[out.length - 1] < max) out.push(out.length * step);
  return out;
}

export function nearest(points: Point[], second: number): number {
  let best = 0;
  points.forEach((p, i) => { if (Math.abs(p.second - second) < Math.abs(points[best].second - second)) best = i; });
  return best;
}

export const sameSet = (a: FixId[], b: FixId[]) => a.length === b.length && a.every((x) => b.includes(x));

export function price(chosen: FixId[], costs: Costs) {
  const days = chosen.reduce((s, f) => s + costs.fixes[f].days, 0);
  const monthly = chosen.reduce((s, f) => s + costs.fixes[f].monthly, 0);
  return { days, monthly, firstYear: days * costs.dayRate + 12 * monthly };
}

/** Devices already built cannot take a firmware fix. */
export const withoutFirmware = (chosen: FixId[], fixes: FixInfo[]) =>
  chosen.filter((id) => fixes.find((f) => f.id === id)?.team !== "FIRMWARE");

export function holds(upTo: number): string {
  if (upTo === 0) return "Fails at any fleet size";
  if (upTo >= 1_000_000) return "Holds at a million devices and more";
  return `Holds up to about ${full(upTo)} devices`;
}
