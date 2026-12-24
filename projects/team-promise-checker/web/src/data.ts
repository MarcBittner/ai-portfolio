import { HORIZON, MIN_HISTORY } from "./engine";
import type { Team } from "./types";

const DAY = 86400000;
const parse = (iso: string) => new Date(iso + "T00:00:00Z");
const weekend = (d: Date) => d.getUTCDay() % 6 === 0;
export const iso = (d: Date) => d.toISOString().slice(0, 10);

/** The date of the nth working day, where 1 is the first day of the plan. */
export function dateOf(today: string, day: number): Date {
  let d = parse(today);
  while (weekend(d)) d = new Date(+d + DAY);
  for (let n = 1; n < day; ) { d = new Date(+d + DAY); if (!weekend(d)) n++; }
  return d;
}

/** Working days from the start up to and including a date. */
export function daysUntil(today: string, date: string): number {
  let n = 0;
  for (let d = parse(today), end = parse(date), i = 0; d <= end && i < 1000; d = new Date(+d + DAY), i++) if (!weekend(d)) n++;
  return n;
}

export const words = (d: Date) => d.toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
export const finish = (today: string, day: number) => (day >= HORIZON ? "no date" : words(dateOf(today, Math.max(1, day))));

/** Reads a team pasted as JSON, or says in words what is wrong with it. */
export function read(text: string): { team: Team } | { error: string } {
  let t: Team;
  try { t = JSON.parse(text); } catch { return { error: "This is not valid JSON." }; }
  const fail = (error: string) => ({ error });
  const str = (x: unknown) => typeof x === "string" && x.trim() !== "" && x.length <= 120;
  const num = (x: unknown, lo: number, hi: number) => typeof x === "number" && x >= lo && x <= hi;
  const rows = (x: unknown): x is Record<string, unknown>[] => Array.isArray(x) && x.every((r) => r && typeof r === "object" && !Array.isArray(r));
  if (!t || typeof t !== "object" || Array.isArray(t)) return fail("The team must be one JSON object.");
  if (!str(t.today) || !/^\d{4}-\d\d-\d\d$/.test(t.today) || Number.isNaN(+parse(t.today)) || iso(parse(t.today)) !== t.today) return fail("today must be a date like 2026-06-15.");
  if (!num(t.meetings, 0, 0.9)) return fail("meetings must be a share of the day between 0 and 0.9.");
  if (!rows(t.people) || !t.people.length || t.people.length > 25) return fail("people must be a list of 1 to 25.");
  if (!rows(t.projects) || !t.projects.length || t.projects.length > 8) return fail("projects must be a list of 1 to 8.");
  if (!rows(t.tasks) || !t.tasks.length || t.tasks.length > 60) return fail("tasks must be a list of 1 to 60.");
  if (!rows(t.history) || t.history.length > 500) return fail("history must be a list of at most 500 finished tasks.");
  for (const p of t.people) {
    if (!str(p.name)) return fail("Each person needs a name.");
    if (!p.skills || typeof p.skills !== "object" || !Object.values(p.skills).every((l) => l === "can" || l === "learning")) return fail(`${p.name}: each skill must be "can" or "learning".`);
    if (!num(p.support, 0, 1)) return fail(`${p.name}: support must be a share of the day between 0 and 1.`);
    if (p.support > 0 && !str(p.supportSkill)) return fail(`${p.name}: support work needs a supportSkill.`);
    if (!num(p.awayFrom, 0, 1000) || !num(p.awayDays, 0, 1000)) return fail(`${p.name}: awayFrom and awayDays must be counts of working days.`);
  }
  for (const p of t.projects) {
    if (!str(p.id) || !str(p.name)) return fail("Each project needs an id and a name.");
    if (p.promised !== null && !num(p.promised, 1, HORIZON - 1)) return fail(`${p.name}: promised must be a count of working days from 1 to ${HORIZON - 1}, or null.`);
  }
  for (const [list, what] of [[t.people.map((p) => p.name), "people have the name"], [t.projects.map((p) => p.id), "projects have the id"], [t.tasks.map((x) => x.id), "tasks have the id"]] as const) {
    const twice = list.find((x, i) => list.indexOf(x) !== i);
    if (twice !== undefined) return fail(`Two ${what} ${twice}.`);
  }
  for (const x of t.tasks) {
    if (!str(x.id) || !str(x.title) || !str(x.skill)) return fail("Each task needs an id, a title and a skill.");
    if (!t.projects.some((p) => p.id === x.project)) return fail(`${x.title}: there is no project ${String(x.project)}.`);
    if (!num(x.days, 0.1, 200)) return fail(`${x.title}: days must be between 0.1 and 200.`);
    if (!Array.isArray(x.needs)) return fail(`${x.title}: needs must be a list of task ids.`);
    const gone = x.needs.find((n) => !t.tasks.some((y) => y.id === n));
    if (gone !== undefined) return fail(`${x.title}: it needs ${String(gone)}, which is not in the list.`);
  }
  if (t.history.filter((h) => num(h.estimate, 0.01, 1000) && num(h.actual, 0.01, 1000)).length < MIN_HISTORY) return fail(`history needs at least ${MIN_HISTORY} finished tasks with an estimate and an actual.`);
  return {
    team: {
      today: t.today, meetings: t.meetings,
      people: t.people.map((p) => ({ name: p.name, role: String(p.role ?? ""), skills: { ...p.skills }, support: p.support, supportSkill: String(p.supportSkill ?? ""), awayFrom: p.awayFrom, awayDays: p.awayDays, goal: String(p.goal ?? "") })),
      projects: t.projects.map((p) => ({ id: p.id, name: p.name, promised: p.promised, to: String(p.to ?? "") })),
      tasks: t.tasks.map((x) => ({ id: x.id, project: x.project, title: x.title, skill: x.skill, days: x.days, needs: [...x.needs], optional: x.optional === true })),
      history: t.history.filter((h) => h.estimate > 0 && h.actual > 0).map((h) => ({ title: String(h.title ?? ""), estimate: h.estimate, actual: h.actual })),
    },
  };
}
