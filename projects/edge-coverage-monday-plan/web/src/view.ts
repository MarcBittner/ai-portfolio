import type { Engineer, Fault, Plan, Planned, Site, Week } from "./api";

export const whole = (n: number) => Math.round(n).toLocaleString("en-US");
export const plural = (n: number, one: string, many = `${one}s`) => `${whole(n)} ${n === 1 ? one : many}`;
export const dayCount = (d: number) => (d === 1 ? "1 day" : d === 0.5 ? "half a day" : `${d} days`);

export type Status = "down" | "blind" | "partly" | "soon" | "fine";
export const STATUS: Record<Status, string> = {
  blind: "Up, not watching", down: "Down", partly: "Up, some footage lost", soon: "Watching, will stop this week", fine: "Watching",
};

export function status(site: Site, faults: Fault[]): Status {
  if (!site.up) return "down";
  if (site.now === 0) return "blind";
  const hits = faults.flatMap((f) => f.sites[site.name] ?? []);
  if (site.now < 1 || hits.some((h) => h.lost < 1)) return "partly";
  return hits.length ? "soon" : "fine";
}

export function headline(week: Week): { up: number; all: number; blind: number } {
  const up = week.sites.filter((s) => s.up);
  return { up: up.length, all: week.sites.length, blind: up.filter((s) => s.now < 0.8).length };
}

const SHORT: Record<string, string> = {
  release: "Roll back", stopped: "Restart model", frozen: "Frozen picture", clock: "Wrong clock",
  heat: "Hot box", uplink: "Line down", silent: "No sign of life", certificate: "Certificates",
};
export const short = (f: Fault) => SHORT[f.kind] ?? f.title;

export interface Block { kind: "fix" | "dated" | "planned" | "free" | "away"; text: string; halves: number; back?: string; fault?: string }

/** One engineer's ten half days: fixes first, then work with a date, then what is left of the planned work. */
export function blocks(e: Engineer, plan: Plan, planned: Planned[], faults: Fault[]): Block[] {
  const out: Block[] = [];
  let used = 0;
  const room = Math.floor(e.days * 2);
  const add = (b: Block) => {
    const halves = Math.min(b.halves, room - used);
    if (halves <= 0) return;
    out.push({ ...b, halves });
    used += halves;
  };
  for (const w of plan.work[e.name] ?? []) {
    const f = faults.find((x) => x.id === w.fault)!;
    add({ kind: "fix", text: short(f), halves: Math.max(1, Math.round(w.days * 2)), back: w.back, fault: f.id });
  }
  const mine = planned.filter((p) => p.owner === e.name);
  for (const p of mine.filter((p) => p.fixed)) add({ kind: "dated", text: p.name, halves: Math.ceil(p.days * 2) });
  for (const p of mine.filter((p) => !p.fixed)) add({ kind: "planned", text: p.name, halves: Math.round((p.days - (plan.stopped[p.name] ?? 0)) * 2) });
  add({ kind: "free", text: "Free", halves: room - used });
  if (room < 10) out.push({ kind: "away", text: "Not here", halves: 10 - room });
  return out;
}

/** What the reader's change did, compared with the plan before it. */
export function change(before: Week, after: Week): string[] {
  const out: string[] = [];
  const diff = Math.round(after.best.lost) - Math.round(before.best.lost);
  const promises = after.best.broken - before.best.broken;
  if (diff) out.push(`${whole(Math.abs(diff))} ${diff > 0 ? "more" : "fewer"} camera ${Math.abs(diff) === 1 ? "hour" : "hours"} lost.`);
  if (promises) out.push(`${whole(Math.abs(promises))} ${promises > 0 ? "more" : "fewer"} ${Math.abs(promises) === 1 ? "promise" : "promises"} broken.`);
  const owner = (w: Week, id: string) => Object.entries(w.best.work).find(([, work]) => work.some((x) => x.fault === id));
  for (const f of after.faults) {
    if (!before.faults.some((x) => x.id === f.id)) continue;
    const [a, b] = [owner(before, f.id), owner(after, f.id)];
    const [was, now] = [a?.[1].find((x) => x.fault === f.id), b?.[1].find((x) => x.fault === f.id)];
    if (was && !now) out.push(`${short(f)}: not fixed this week, because ${after.best.left[f.id]}.`);
    else if (!was && now) out.push(`${short(f)}: now fixed by ${b![0]}, back ${now.back}.`);
    else if (was && now && (a![0] !== b![0] || was.back !== now.back))
      out.push(`${short(f)}: ${a![0] === b![0] ? `still ${b![0]}` : `${b![0]} instead of ${a![0]}`}, ${was.back === now.back ? `back ${now.back} as before` : `back ${now.back} instead of ${was.back}`}.`);
  }
  for (const [name, d] of Object.entries(after.best.at_risk)) if (!before.best.at_risk[name]) out.push(`${name}: has a date, and ${dayCount(d)} of it has nobody.`);
  return out;
}

/** Customers whose promise only one of the two plans keeps. */
export function promiseReasons(best: Plan, tickets: Plan): string[] {
  return Object.entries(best.customers).filter(([n, c]) => c.broken !== tickets.customers[n].broken).map(([n, c]) =>
    `${c.broken ? "Breaks" : "Keeps"} the promise to ${n}: ${c.watched.toFixed(1)}% watched instead of ${tickets.customers[n].watched.toFixed(1)}%.`);
}
