import type { Check, Engineer, Pair, Plan, RotaWeek, Seat } from "./types";

export const bands = ["day", "night"] as const;
export const roles = ["primary", "secondary"] as const;
export const roleNames = ["Primary", "Backup"];

const months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const date = (iso: string, add = 0) => {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d + add));
};

export const isoAfter = (iso: string, days: number) => date(iso, days).toISOString().slice(0, 10);

export function range(start: string, from: number, to: number, short = false): string {
  const a = date(start, from), b = date(start, to);
  const name = (d: Date) => short ? months[d.getUTCMonth()].slice(0, 3) : months[d.getUTCMonth()];
  return a.getUTCMonth() === b.getUTCMonth()
    ? `${a.getUTCDate()} to ${b.getUTCDate()} ${name(b)}` : `${a.getUTCDate()} ${name(a)} to ${b.getUTCDate()} ${name(b)}`;
}

export const money = (n: number) => `$${Math.round(n).toLocaleString("en-US")}`;
export const count = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
export const num = (n: number) => String(Math.round(n * 10) / 10);

export const place = (zone: string) =>
  zone === "America/New_York" ? "Eastern" : zone === "Asia/Kolkata" ? "India" : zone.slice(zone.lastIndexOf("/") + 1).replace(/_/g, " ");

export const response = (minutes: number) => minutes === 0 ? "Business hours" : `24x7, ${minutes} min`;

export const holder = (rota: RotaWeek[], s: Seat) => rota[s.week]?.[bands[s.band]][roles[s.role]] ?? null;

export function put(rota: RotaWeek[], s: Seat, name: string | null): RotaWeek[] {
  return rota.map((w, i) => i !== s.week ? w : { ...w, [bands[s.band]]: { ...w[bands[s.band]], [roles[s.role]]: name } });
}

/** "9 to 12 March", or one day when both ends are the same. */
export const days = (from: string, to: string) => from === to ? `${date(from).getUTCDate()} ${months[date(from).getUTCMonth()]}` : range(from, 0, Math.round((date(to).getTime() - date(from).getTime()) / 86_400_000));

/** The numbers of the findings that touch each seat, as printed in the grid and in the list. */
export function marks(check: Check): Map<string, number[]> {
  const map = new Map<string, number[]>();
  check.findings.forEach((f, i) => f.seats.forEach((s) => {
    const key = seatKey(s);
    map.set(key, [...new Set([...(map.get(key) ?? []), i + 1])]);
  }));
  return map;
}
export const seatKey = (s: Seat) => `${s.week}.${s.band}.${s.role}`;

/** With nobody on call every promise breaks, and a list of them all tells the reader nothing. */
export const isEmpty = (plan: Plan, check: Check) => check.emptySeats === plan.weeks * 4;

export function verdict(plan: Plan, check: Check): string {
  const n = check.findings.length;
  if (isEmpty(plan, check)) return "This rota is empty.";
  if (n === 0) return "This rota holds. Every client promise, contract and rest rule is kept.";
  const things = `${count(n, "thing")} ${n === 1 ? "breaks" : "break"}`;
  return check.emptySeats === 0 ? `This rota looks full. Publish it and ${things}.` : `${count(check.emptySeats, "seat")} empty. Publish it and ${things}.`;
}

const vacate = (rota: RotaWeek[], gone: (name: string) => boolean): RotaWeek[] => {
  const clean = (p: Pair): Pair => ({ primary: p.primary && gone(p.primary) ? null : p.primary, secondary: p.secondary && gone(p.secondary) ? null : p.secondary });
  return rota.map((w) => ({ day: clean(w.day), night: clean(w.night) }));
};

export const removePerson = (p: Plan, name: string): Plan =>
  ({ ...p, team: p.team.filter((e) => e.name !== name), rota: vacate(p.rota, (n) => n === name) });

export const removeApp = (p: Plan, name: string): Plan => ({
  ...p, apps: p.apps.filter((a) => a.name !== name),
  team: p.team.map((e) => ({
    ...e, canFix: e.canFix.filter((a) => a !== name), learning: e.learning.filter((a) => a !== name),
    readyFromWeek: Object.fromEntries(Object.entries(e.readyFromWeek).filter(([a]) => a !== name)),
  })),
});

export function setWeeks(p: Plan, weeks: number): Plan {
  const empty = (): RotaWeek => ({ day: { primary: null, secondary: null }, night: { primary: null, secondary: null } });
  return { ...p, weeks, lockedWeeks: Math.min(p.lockedWeeks, weeks - 1), rota: Array.from({ length: weeks }, (_, i) => p.rota[i] ?? empty()) };
}

export type Skill = "fixes" | "shadowing" | "from" | "no";
export const skill = (e: Engineer, app: string): Skill =>
  e.canFix.includes(app) ? "fixes" : e.readyFromWeek[app] ? "from" : e.learning.includes(app) ? "shadowing" : "no";

/** One press moves a person from no, to shadowing, to can fix, and back to no. */
export function nextSkill(e: Engineer, app: string): Engineer {
  const now = skill(e, app);
  const without = (l: string[]) => l.filter((a) => a !== app);
  const { [app]: _, ...ready } = e.readyFromWeek;
  return {
    ...e, readyFromWeek: ready,
    canFix: now === "shadowing" || now === "from" ? [...without(e.canFix), app] : without(e.canFix),
    learning: now === "no" ? [...without(e.learning), app] : without(e.learning),
  };
}

export const awayText = (e: Engineer) => e.away.map((a) => a.from === a.to ? a.from : `${a.from}..${a.to}`).join("; ");

export function teamSheet(p: Plan): string {
  const head = ["Name", "Employment", "Time zone", "Can fix", "Learning", "Allowed hours", "Max weeks", "Max night weeks", "Hours limit", "Support hours",
    "Project hours", "Standby per week", "Hourly rate", "Load before", "On call week before", "Away"];
  return [head, ...p.team.map((e) => [e.name, e.employment, e.zone, e.canFix.join("; "), e.learning.join("; "), e.window, e.maxWeeks, e.maxNightWeeks,
    e.hoursLimit, e.supportHours, e.projectHours, e.standbyPerWeek, e.hourlyRate, e.loadBefore, e.onCallWeekBefore ? "yes" : "no", awayText(e)])]
    .map((r) => r.join("\t")).join("\n");
}

export function agreementSheet(p: Plan): string {
  return [["App", "Client", "Stack", "Response", "Day calls", "Night calls", "Hours per call"],
    ...p.apps.map((a) => [a.name, a.client, a.stack, a.responseMinutes || "business hours", a.dayCalls, a.nightCalls, a.hoursPerCall])]
    .map((r) => r.join("\t")).join("\n");
}

/** A cell that starts with = + - or @ would run as a formula when the file is opened in a spreadsheet. */
const cell = (s: string) => `"${(/^[=+\-@]/.test(s) ? `'${s}` : s).replace(/"/g, '""')}"`;

export function rotaCsv(p: Plan): string {
  const rows = p.rota.flatMap((w, i) => bands.map((b) => [isoAfter(p.start, 7 * i), b, w[b].primary ?? "", w[b].secondary ?? ""]));
  return [["Week starting", "Shift", "Primary", "Backup"], ...rows].map((r) => r.map(cell).join(",")).join("\r\n");
}
