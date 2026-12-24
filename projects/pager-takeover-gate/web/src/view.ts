import type { Board, Incident, Result, Service } from "./types";

export function headline(b: Board, edited: boolean): string {
  const { incidents, missed, pages } = b.totals;
  const times = `${pages} ${pages === 1 ? "time" : "times"}`;
  if (edited) {
    return missed === 0
      ? `With your changes the pager would have rung ${times}, and in time for all ${incidents} incidents.`
      : `With your changes the pager would have rung ${times}. It would still fail ${missed} of ${incidents} incidents.`;
  }
  return missed === 0
    ? `The pager rang ${times}, and in time for all ${incidents} incidents.`
    : `The pager rang ${times}. In ${missed} of ${incidents} incidents nobody was paged in time.`;
}

export type Verdict = { label: string; tone: "take" | "wait" | "stop"; why: string };

export function verdict(b: Board, s: Result): Verdict {
  if (b.plan.take.includes(s.name)) return { label: "Take the pager", tone: "take", why: "Ready, and it fits the rotation." };
  if (s.ready) return { label: "Ready, no room", tone: "wait", why: b.plan.left[s.name] ?? "" };
  const more = s.blockers.length - 1;
  return { label: "Not ready", tone: "stop", why: s.blockers[0].text + (more > 0 ? ` And ${more} more.` : "") };
}

export function outcome(i: Incident, limit: number): string {
  if (i.status === "missed") return "Nobody paged";
  if (i.status === "late") return `Paged after ${i.minutes} min, limit ${limit}`;
  return i.minutes === 0 ? "Paged before it began to hurt" : `Paged after ${i.minutes} min`;
}

export function withMonitor(file: string, block: string): string {
  const key = /resource "datadog_monitor" "([^"]+)"/.exec(block)?.[1];
  const kept = key ? removeMonitor(file, key) : file;
  return `${kept.trimEnd()}\n\n${block.trim()}\n`.trimStart();
}

/** Takes out one of our own generated blocks: it starts with a comment line and closes with a brace in column one. */
function removeMonitor(file: string, key: string): string {
  const lines = file.split("\n");
  const at = lines.findIndex((l) => l.startsWith(`resource "datadog_monitor" "${key}"`));
  if (at < 0) return file;
  const end = lines.findIndex((l, i) => i > at && l === "}");
  if (end < 0) return file;
  const from = at > 0 && lines[at - 1].startsWith("# ") ? at - 1 : at;
  return [...lines.slice(0, from), ...lines.slice(end + 1)].join("\n");
}

export function clock(clock0: string, minutes: number): string {
  return new Date(Date.parse(`${clock0}:00Z`) + minutes * 60000).toISOString().slice(11, 16);
}

export function ticks(max: number): number[] {
  if (!(max > 0)) return [0];
  const raw = max / 4;
  const p = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((k) => k * p).find((k) => k >= raw)!;
  return Array.from({ length: Math.floor(max / step) + 1 }, (_, i) => +(i * step).toPrecision(6));
}

export function sameServices(a: Service[], b: Service[]): boolean {
  return JSON.stringify(a) === JSON.stringify(b);
}
