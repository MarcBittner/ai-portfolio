import type { Scenario, Service } from "./types";

export const FILE_NAMES = ["kickoffs.csv", "workloads.yaml", "platform.tf", "policy.yaml"];

export function clock(minute: number): string {
  const m = ((Math.round(minute) % 1440) + 1440) % 1440;
  return `${((Math.floor(m / 60) + 11) % 12) + 1}:${String(m % 60).padStart(2, "0")} ${m < 720 ? "am" : "pm"}`;
}

export const money = (n: number) => `$${Math.round(n).toLocaleString("en-US")}`;

export const mins = (n: number) => (n > 0 && n < 1 ? "under 1" : Math.round(n).toLocaleString("en-US"));

/** The server tries turnouts up to 300%. */
export const holds = (percent: number) => (percent >= 300 ? "300% or more" : `${percent}%`);

/** Failing minutes added over services: the total people-facing damage of an evening. */
export const failing = (s: Scenario) => s.services.reduce((sum, x) => sum + x.bad, 0);

export function hourTicks(start: number, length: number, every = 60): number[] {
  const out: number[] = [];
  for (let m = Math.ceil(start / every) * every; m < start + length; m += every) out.push(m);
  return out;
}

export function top(s: Service): number {
  return Math.max(1, ...s.timeline.needed, ...s.timeline.ready) * 1.08;
}

type Scale = (v: number) => number;

export function line(values: number[], x: Scale, y: Scale): string {
  return values.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join("");
}

/** Runs of failing minutes, as [first, last] indexes. */
export function runs(short: boolean[]): [number, number][] {
  const out: [number, number][] = [];
  short.forEach((bad, i) => {
    if (!bad) return;
    const last = out[out.length - 1];
    if (last && last[1] === i - 1) last[1] = i;
    else out.push([i, i]);
  });
  return out;
}

export function diffKind(l: string): string {
  if (l.startsWith("+++") || l.startsWith("---")) return "file";
  if (l.startsWith("@@")) return "at";
  return l.startsWith("+") ? "add" : l.startsWith("-") ? "del" : "";
}
