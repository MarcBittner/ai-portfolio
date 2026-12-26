import type { Answer, Picture, Plan } from "./api";

export const short = (id: string) => id.split("/").pop()!;
export const count = (n: number, one: string, many = one + "s") => `${n} ${n === 1 ? one : many}`;
export const list = (x: string[]) => (x.length < 2 ? x.join("") : `${x.slice(0, -1).join(", ")} and ${x[x.length - 1]}`);
export const money = (n: number) => Math.round(n).toLocaleString("en-US");

export function clock(seconds: number): string {
  const s = Math.round(seconds);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

export type Bar = { kind: "wait" | "gap" | "start" | "never"; from: number; to: number };

/** Waiting, then the gap until the next try, then starting. A workload that never starts waits to the right edge. */
export function bars(x: Picture[string], end: number): Bar[] {
  const out: Bar[] = [];
  let at = 0;
  for (const s of x.steps) {
    if (s.to === null || s.up === null) return [...out, { kind: "never", from: s.from, to: end }];
    if (s.up > s.from) out.push({ kind: "wait", from: s.from, to: s.up });
    if (s.to > s.up) out.push({ kind: "gap", from: s.up, to: s.to });
    at = s.to;
  }
  return x.ready === null ? out : [...out, { kind: "start", from: at, to: x.ready }];
}

export function span(...pictures: Picture[]): number {
  const last = Math.max(60, ...pictures.flatMap((p) => Object.values(p).map((x) => x.ready ?? 0)));
  const step = [60, 120, 300, 600, 1200, 1800, 3600, 7200].find((s) => last / s <= 8) ?? 14400;
  return Math.ceil((last * 1.02) / step) * step;
}

export function ticks(end: number): number[] {
  const step = [60, 120, 300, 600, 1200, 1800, 3600, 7200].find((s) => end / s <= 8) ?? 14400;
  return Array.from({ length: Math.floor(end / step) + 1 }, (_, i) => i * step);
}

/** The gaps between two tries along the way to the slowest service. They are in no file, so they surprise people. */
export function lostToRetries(p: Picture): number {
  return Math.max(0, ...Object.values(p).map((x) => x.steps.reduce((t, s) => t + (s.to !== null && s.up !== null ? s.to - s.up : 0), 0)));
}

export function sameSet(a: string[], b: string[]): boolean {
  return a.length === b.length && a.every((x) => b.includes(x));
}

/** Adds one change to those chosen. Letting every pod pass takes the place of the exceptions for single namespaces. */
export function pick(chosen: string[], id: string): string[] {
  const [kind, checker] = id.split("|");
  const rest = chosen.filter((x) => x !== id && !(kind === "ignore" && x.startsWith(`exempt|${checker}|`)));
  return chosen.includes(id) ? chosen : [...rest, id];
}

export function note(a: Answer, plan: Plan): string {
  const all = a.workloads.length, crew = plan.staff;
  const lines = [
    a.loops_now
      ? `Today, if this region goes dark, ${a.back_now} of our ${all} platform services come back by themselves. The other ${all - a.back_now} stay down until a person steps in.`
      : `If this region goes dark, ${all === 1 ? "our one platform service comes back by itself" : `all ${all} platform services come back by themselves`}, by our files in about ${count(a.minutes_now!, "minute")}.`,
  ];
  if (plan.fixes.length) {
    lines.push(plan.loops
      ? `The ${count(plan.fixes.length, "change")} chosen so far do not solve this yet.`
      : `${count(plan.fixes.length, "change")} and ${count(plan.days, "day")} of work: then they all come back in about ${plan.minutes} minutes.`);
    if (crew.ok && !plan.loops) {
      const people = new Set(Object.values(crew.who)).size;
      lines.push(`${count(people, "engineer")} can do this within the week.`);
      if (crew.held.length) lines.push(`${list(crew.held)} waits until then, because it would copy the same fault into a new region.`);
      if (crew.paused.length) lines.push(`We pause ${list(crew.paused)} for a week, at a cost of ${money(crew.cost)}.`);
    } else if (!crew.ok) lines.push(`We cannot staff this in one week: ${crew.why_not}`);
    lines.push("What we give up:", ...plan.fixes.map((f) => `- ${f.gives_up}`));
  }
  if (a.loops_now) lines.push("Until this is live and rehearsed, a full outage needs a person who can remove the first block by hand.");
  return lines.join("\n");
}
