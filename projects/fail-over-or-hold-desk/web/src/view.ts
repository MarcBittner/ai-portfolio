import type { Advice } from "./types";

export const num = (n: number) => Math.round(n).toLocaleString("en-US");

/** Clock time a number of minutes after the scenario's own "now", which is UTC. */
export function clock(now: string, minutes: number): string {
  const at = Date.parse(now.endsWith("Z") || /[+-]\d\d:\d\d$/.test(now) ? now : `${now}Z`);
  return Number.isNaN(at) ? "--:--" : new Date(at + minutes * 60_000).toISOString().slice(11, 16);
}

export function decisionText(a: Pick<Advice, "decision" | "moved" | "users">, west: string): string {
  if (a.decision === "done") return "Moved";
  if (a.decision === "hold") return "Hold";
  if (a.decision === "move_all") return `Move all to ${west}`;
  return `Move ${Math.min(99, Math.max(1, Math.round((100 * a.moved) / a.users)))}% to ${west}`;
}

export function slaText(a: Pick<Advice, "back_at" | "sla_in">): { text: string; late: boolean } {
  if (a.back_at === null) return { text: "Nothing to restore", late: false };
  const spare = Math.round(a.sla_in - a.back_at);
  return spare >= 0 ? { text: `inside SLA by ${spare} min`, late: false } : { text: `misses SLA by ${-spare} min`, late: true };
}

/** Even tick marks for a time axis that ends at `end`. */
export function ticks(end: number): number[] {
  const step = [5, 10, 15, 30, 60, 120, 240, 480].find((s) => end / s <= 8) ?? 960;
  return Array.from({ length: Math.floor(end / step) + 1 }, (_, i) => i * step);
}

export function parseNumber(text: string, min: number, max: number, whole: boolean): number | null {
  const n = Number(text.replaceAll(",", "").trim());
  if (!text.trim() || !Number.isFinite(n) || n < min || n > max || (whole && !Number.isInteger(n))) return null;
  return n;
}

export function newId(name: string, taken: string[]): string {
  const base = name.toLowerCase().replace(/[^a-z0-9_-]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 30) || "service";
  let id = base;
  for (let i = 2; taken.includes(id); i++) id = `${base}-${i}`;
  return id;
}
