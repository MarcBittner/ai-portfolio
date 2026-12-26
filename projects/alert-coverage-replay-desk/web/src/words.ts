import type { Evidence } from "./evidence";
import type { Fix, Tried } from "./advise";
import { DAY, SEVERITIES, clock, mod, offset, type Desk, type Log, type Severity } from "./model";
import { onTime, type Replay } from "./replay";

export const dollars = (v: number) => "$" + Math.round(v).toLocaleString("en-US");
export const count = (n: number, one: string, many = one + "s") => `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;
export const share = (v: number) => {
  const p = v * 100;
  // Never round a miss up to a clean 100%.
  if (p > 0 && p < 0.1) return "<0.1%";
  return p > 99.9 && p < 100 ? "99.9%" : `${Number(p.toFixed(1))}%`;
};
export const span = (minutes: number) =>
  minutes < 60 ? `${Math.round(minutes)} minutes` : minutes % 60 ? `${Number((minutes / 60).toFixed(1))} hours` : count(minutes / 60, "hour");
export const local = (d: Desk, site: string, utc: number) => clock(utc + offset(d.sites.find((s) => s.name === site)!.zone, d.clocks));
export const utc = (d: Desk, site: string, minute: number) => mod(minute - offset(d.sites.find((s) => s.name === site)!.zone, d.clocks), DAY);

export function fixText(d: Desk, f: Fix): string {
  if (f.kind === "agent") return `Let the agent close "${f.rule}" when it finds nothing`;
  if (f.kind === "work") {
    const w = d.work.find((x) => x.id === f.id)!;
    return `Move "${w.name}" from ${clock(w.start)} to ${clock(f.start)} in ${w.site}`;
  }
  const s = d.shifts.find((x) => x.id === f.id)!;
  if (f.kind === "hire") return `Hire one analyst for ${s.name}, Monday to Friday`;
  return `Start ${s.name} ${span(Math.abs(f.by))} ${f.by < 0 ? "earlier" : "later"}, at ${clock(s.start + f.by)} local time`;
}
export const costText = (cost: number) => (cost > 0 ? `${dollars(cost)} a year` : "No cost");
/** How long nobody is on the queue, or nothing when somebody always is. */
export const emptyText = (empty: number, log: Log) => (empty ? `nobody is on the queue for ${span(empty)} of these ${count(log.days, "day")}` : "");
export const lateText = (late: Record<Severity, number>) => `${late.critical} critical, ${late.high} high`;

export interface Slot { critical: number; high: number; people: number; low: number }
/** Late serious alerts and people on the queue for each half hour of a UTC weekday or weekend day. */
export function dayShape(r: Replay, d: Desk, log: Log, weekend: boolean): Slot[] {
  const first = new Date(log.start + "T00:00:00Z").getUTCDay();
  const isWeekend = (day: number) => [0, 6].includes((first + day) % 7);
  const slots = Array.from({ length: 48 }, () => ({ critical: 0, high: 0, people: 0, low: Infinity }));
  let days = 0;
  for (let day = 0; day < log.days; day++) {
    if (isWeekend(day) !== weekend) continue;
    days++;
    for (let m = 0; m < DAY; m++) {
      const s = slots[Math.floor(m / 30)];
      s.people += r.people[day * DAY + m] / 30;
      s.low = Math.min(s.low, r.people[day * DAY + m]);
    }
  }
  log.alerts.forEach((a, i) => {
    if ((a.severity === "critical" || a.severity === "high") && r.waits[i] > d.limits[a.severity] && isWeekend(Math.floor(a.at / DAY)) === weekend)
      slots[Math.floor((a.at % DAY) / 30)][a.severity]++;
  });
  return slots.map((s) => ({ ...s, people: days ? s.people / days : 0, low: days ? s.low : 0 }));
}

export interface Hole { from: number; to: number; late: number; all: number; weekend: boolean; site: string; causes: string[] }
/** The stretch of the day with the most late serious alerts, and what in the roster coincides with it.
 *  Null when it holds less than a third of them: then the hour is not the cause. */
export function worstHole(r: Replay, d: Desk, log: Log): Hole | null {
  const days = [false, true].map((weekend) => ({ weekend, slots: dayShape(r, d, log, weekend) }));
  const sum = (s: Slot) => s.critical + s.high;
  const all = days.reduce((t, x) => t + x.slots.reduce((u, s) => u + sum(s), 0), 0);
  if (!all) return null;
  const day = Math.max(...days[0].slots.map(sum)) >= Math.max(...days[1].slots.map(sum)) ? days[0] : days[1];
  const top = Math.max(...day.slots.map(sum));
  const peak = day.slots.findIndex((s) => sum(s) === top);
  let a = peak, b = peak;
  while (a > 0 && sum(day.slots[a - 1]) >= top / 4) a--;
  while (b < 47 && sum(day.slots[b + 1]) >= top / 4) b++;
  const from = a * 30, to = (b + 1) * 30;
  const late = day.slots.slice(a, b + 1).reduce((t, s) => t + sum(s), 0);
  if (late < all / 3) return null;
  const overlaps = (start: number, length: number) => [0, DAY].some((k) => start < to + k && start + length > from + k);
  const work = d.work.filter((w) => w.people > 0 && (!day.weekend || w.weekend) && overlaps(utc(d, w.site, w.start), w.length));
  const causes = work.map((w) => `"${w.name}" takes ${count(w.people, "person", "people")} in ${w.site} off the queue from ${clock(utc(d, w.site, w.start))} to ${clock(utc(d, w.site, w.start) + w.length)} UTC.`);
  const low = Math.min(...day.slots.slice(a, b + 1).map((s) => s.low));
  const staffed = d.shifts.filter((s) => (day.weekend ? s.weekend : s.weekday) > 0);
  const on = staffed.filter((s) => overlaps(utc(d, s.site, s.start), s.length));
  const site = work[0]?.site ?? on[0]?.site ?? d.sites[0].name;
  for (const s of staffed) {
    const start = utc(d, s.site, s.start), end = mod(start + s.length, DAY);
    if (end > from && end < to) causes.push(`${s.name} ends at ${clock(end)} UTC.`);
    if (start > from && start <= to) causes.push(`${s.name} starts at ${clock(start)} UTC.`);
  }
  causes.push(low === 0 ? "For part of this time nobody watches the queue." : `As few as ${count(low, "person", "people")} watch the queue in this time.`);
  return { from, to, all, site, weekend: day.weekend, causes, late };
}

export function evidenceText(e: Evidence, limit: number): string {
  if (e.cases === 0) return e.critical === e.alerts ? "Critical alerts stay with people." : "The log holds no harmless verdict to judge.";
  const seen = `${count(e.misses, "real alert")} among ${e.cases.toLocaleString("en-US")} that the agent called harmless`;
  if (e.allowed) return `${seen}. The true rate is at most ${share(e.bound)} (95% confidence), under your limit of ${share(limit)}.`;
  const more = e.misses === 0 ? `It takes ${e.needs} cases without a miss to show that.` : `With ${count(e.misses, "miss", "misses")} it would take ${e.needs.toLocaleString("en-US")} cases.`;
  return `${seen}. The true rate could be as high as ${share(e.bound)}, over your limit of ${share(limit)}. ${more}`;
}

export function note(d: Desk, r: Replay, log: Log, hole: Hole | null, plan: Tried | null, people: Tried | null, evidence: Evidence[], ok: boolean, assumes: string[] = []): string {
  const lines = [
    `Round-the-clock alert coverage, replay of ${count(log.days, "day")} from ${log.start}`,
    ...(assumes.length ? [`\nThis replay assumes:`, ...assumes.map((a) => "- " + a)] : []),
    `\nHow long alerts waited:`,
    ...SEVERITIES.map((s) => `- ${s[0].toUpperCase() + s.slice(1)}: ${r.late[s].toLocaleString("en-US")} of ${r.count[s].toLocaleString("en-US")} waited longer than ${span(d.limits[s])}. ${share(onTime(r, s))} on time, target ${share(d.target[s])}.`),
  ];
  if (hole) lines.push(`\nWorst time: ${clock(hole.from)} to ${clock(hole.to)} UTC, ${hole.weekend ? "weekends" : "Monday to Friday"}, with ${hole.late} of the ${hole.all} late critical and high alerts.`, ...hole.causes.map((c) => "- " + c));
  if (r.closed) lines.push(`\nThe agent closed ${count(r.closed, "alert")}. ${r.missed ? `${count(r.missed, "of them was", "of them were")} real.` : "None of them was real."}`);
  const say = (title: string, t: Tried) => {
    lines.push(`\n${title}:`, ...t.fixes.map((f) => "- " + fixText(d, f)),
      `Result in the replay: late ${lateText(t.late)}. ${costText(t.cost)}. ${t.meets ? "Every target is met." : "The targets are still missed."}${t.missed > r.missed ? ` The agent would have closed ${count(t.missed - r.missed, "real alert")} in this log.` : ""}${t.empty ? ` With it, ${emptyText(t.empty, log)}.` : ""}`);
  };
  if (ok) lines.push(r.empty ? `\nEvery target is met in this replay, but ${emptyText(r.empty, log)}.` : "\nEvery target is met in this replay. No change is asked for.");
  else if (plan) say(plan.meets ? "Proposed" : "Closest to the target, but not enough", plan);
  else lines.push("\nNo change that was tried helps. The targets, the hours or the budget have to move.");
  if (people) say("Without the agent", people);
  const held = evidence.filter((e) => e.cases > 0 && !e.allowed);
  if (held.length) lines.push(`\nNot safe to hand to the agent yet: ${held.map((e) => e.rule).join(", ")}.`);
  return lines.join("\n");
}
