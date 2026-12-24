import type { Alarm, Bucket, Cause, Result } from "./types";

export const CAUSE: Record<Cause, { tag: string; why: string }> = {
  water: { tag: "Water", why: "Water was running at this time in the rebuilt data too." },
  planned: { tag: "Planned use", why: "Water flowed, and a planned use covers it." },
  gap: { tag: "Gateway gap", why: "The gateway was silent, then caught up. The whole volume was read as one short burst." },
  reset: { tag: "Gateway reboot", why: "The counter fell back, as it does after a restart. The drop was read as a rollover." },
  spike: { tag: "Bad sample", why: "One counter value jumped and came back. It is not water." },
  swap: { tag: "Meter replaced", why: "A new serial took over. Its counter was read as if the old one had run on." },
  other: { tag: "Not reproduced", why: "The rebuilt data does not raise this alarm." },
};

/** Alarms the rebuilt data raises where the current feed raised none. */
export function missedByProduction(result: Result): Alarm[] {
  return result.rebuilt.alarms.filter(
    (a) => !result.production.some((p) => p.meter_id === a.meter_id && p.start < a.end && p.end > a.start),
  );
}

export function counts(result: Result) {
  const water = result.production.filter((a) => a.cause === "water").length;
  const planned = result.production.filter((a) => a.cause === "planned").length;
  return {
    closures: result.production.length,
    water,
    planned,
    data: result.production.length - water - planned,
    missed: missedByProduction(result).length,
    blind: result.rebuilt.blind.length,
  };
}

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

export function headline(result: Result, rebuilt: boolean): string {
  const c = counts(result);
  if (!result.rebuilt.quality.rows) return "No row could be read.";
  if (!rebuilt) return `${plural(c.closures, "valve closure", "valve closures")}. Which were water?`;
  const parts = [c.closures ? `${c.water} water` : "No valve closures"];
  if (c.data) parts.push(`${c.data} bad data`);
  if (c.planned) parts.push(`${c.planned} planned`);
  if (c.missed) parts.push(`${plural(c.missed, "leak", "leaks")} missed`);
  if (c.blind) parts.push(`${plural(c.blind, "meter", "meters")} blind`);
  return parts.join(", ") + ".";
}

export const registerLabel = (serial: string) => `Register ${serial} and replay`;
export const useLabel = (minutes: number) => `Use ${minutes} minutes`;

/** SVG path over a 1000 x 100 box. Unknown buckets break the line; values above the scale sit on the top edge. */
export function path(series: Bucket[], cap: number, onlyEstimated = false): string {
  const width = 1000 / Math.max(series.length, 1);
  let out = "";
  let drawing = false;
  series.forEach((bucket, i) => {
    if (!bucket || (onlyEstimated && !bucket[1])) { drawing = false; return; }
    const y = (100 - (Math.min(bucket[0], cap) / cap) * 96).toFixed(1);
    out += `${drawing ? "L" : "M"}${(i * width).toFixed(1)} ${y}H${((i + 1) * width).toFixed(1)}`;
    drawing = true;
  });
  return out;
}

export function when(epoch: number, timezone: string): string {
  return new Intl.DateTimeFormat("en-GB", {
    timeZone: timezone, weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit",
  }).format(new Date(epoch * 1000)).replace(",", "");
}

export const number = (n: number) => Math.round(n).toLocaleString("en-US");
