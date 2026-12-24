import { TASK_LABEL } from "./standards";
import { DAYS, type DayResult, type Shift, type Standards, type Store, type WeekResult } from "./types";
import { hoursOf, paidHours, paidSlots, runDay, runWeek } from "./week";

export const CHANGE_PAY = 0.5; // share of the wage still owed on an hour cancelled inside the notice period

export interface Ask {
  hours: number;
  /** Highest loss, in dollars, that may be accepted for one hour given back. */
  acceptPerHour: number;
  maxSharePct: number;
  daysAhead: number;
  flatFrom: "opening" | "closing";
}

export interface Change { day: number; from: [number, number]; to: [number, number] }
export interface Cut { shifts: Shift[]; hours: number; changes: Change[]; week: WeekResult; changePay: number }
export interface NextHour { perHour: number; loss: number; changePay: number; breaks: string[]; change: Change }
export type Verdict = "gives" | "fix" | "none";

/** What repairs already made put into a store: labor hours, and dollars a week for wages, readers and change pay. */
export interface Extra { hours: number; cost: number }

export interface StorePlan {
  store: Store;
  extra: Extra;
  base: WeekResult;
  flat: Cut;
  plan: Cut;
  verdict: Verdict;
  /** Why this store stops giving. */
  stop: "fix" | "target" | "cap" | "price" | "shifts";
  next: NextHour | null;
}

/** flatHours and planHours are measured against the rosters before any repair. */
export interface Plan { stores: StorePlan[]; asked: number; flatHours: number; planHours: number }

/** Hours a store ends up lighter than before any repair; negative when a repair added more than the plan takes. */
export const lighter = (r: StorePlan, cut = r.plan) => cut.hours - r.extra.hours;

export const insideNotice = (store: Store, daysAhead: number) => daysAhead < store.noticeDays;

/** One person of a shift line gets other times; the rest of the line stays as it was. */
export function changeOne(shifts: Shift[], index: number, start: number, end: number): Shift[] {
  const line = shifts[index];
  const out = shifts.map((s) => ({ ...s }));
  out[index].people--;
  const twin = out.find((s) => s.day === line.day && s.start === start && s.end === end);
  if (twin) twin.people++;
  else out.push({ day: line.day, start, end, people: 1 });
  return tidy(out);
}

export function tidy(shifts: Shift[]): Shift[] {
  return shifts.filter((s) => s.people > 0).sort((a, b) => a.day - b.day || a.start - b.start || a.end - b.end);
}

/** Runs weeks for one store and remembers each day, because a change touches one day only. */
export class Runner {
  private seen = new Map<string, DayResult>();
  constructor(readonly store: Store, readonly std: Standards) {}
  week(shifts: Shift[]): WeekResult {
    return runWeek(this.store, this.std, shifts, (d) => {
      const key = d + ":" + shifts.filter((s) => s.day === d).map((s) => `${s.start}-${s.end}x${s.people}`).join();
      let r = this.seen.get(key);
      if (!r) this.seen.set(key, (r = runDay(this.store, this.std, d, shifts)));
      return r;
    });
  }
}

/** Person half-hours of planned work with no place in the week. */
export const unplaced = (w: WeekResult) => w.days.reduce((n, d) => n + d.tasks.reduce((m, t) => m + t.need - t.placed, 0), 0);

export function newBreaks(before: WeekResult, after: WeekResult): string[] {
  const out: string[] = [];
  after.days.forEach((r, d) => {
    if (r.coverShort > before.days[d].coverShort) out.push(`${DAYS[d]}: selling cover is short`);
    r.tasks.forEach((t) => {
      const was = before.days[d].tasks.find((x) => x.id === t.id);
      if (t.placed < t.need && (!was || was.placed > t.placed)) out.push(`${DAYS[d]}: ${TASK_LABEL[t.id]} no longer fits`);
    });
  });
  return out;
}

function record(changes: Change[], day: number, from: [number, number], to: [number, number]): Change[] {
  const same = changes.findIndex((c) => c.day === day && c.to[0] === from[0] && c.to[1] === from[1]);
  if (same < 0) return [...changes, { day, from, to }];
  return changes.map((c, i) => (i === same ? { ...c, to } : c));
}

function trims(store: Store, shifts: Shift[]) {
  return shifts.flatMap((s, index) =>
    s.end - s.start - 2 < store.minShift ? [] : ([[s.start + 2, s.end], [s.start, s.end - 2]] as [number, number][]).map((to) => ({
      index, day: s.day, from: [s.start, s.end] as [number, number], to,
      hours: (paidSlots(s) - paidSlots({ start: to[0], end: to[1] })) / 2,
    })));
}

/** The cheapest hour this store can still give, or null when shifts cannot get shorter. */
function cheapest(run: Runner, cut: Cut, ask: Ask, limit: number): { cut: Cut; next: NextHour } | null {
  const { store } = run;
  const owed = insideNotice(store, ask.daysAhead) ? CHANGE_PAY * store.wage : 0;
  let best: { cut: Cut; next: NextHour; rank: number[] } | null = null;
  for (const t of trims(store, cut.shifts)) {
    if (t.hours > limit) continue;
    const shifts = changeOne(cut.shifts, t.index, ...t.to);
    const week = run.week(shifts);
    if (week.hardShort > cut.week.hardShort) continue;
    const loss = week.loss.total - cut.week.loss.total;
    const perHour = loss / t.hours + owed;
    const breaks = unplaced(week) > unplaced(cut.week) ? 1 : 0;
    const rank = [Math.round(perHour * 100), breaks, -cut.week.days[t.day].spare];
    const lead = best ? rank.findIndex((r, i) => r !== best!.rank[i]) : 0;
    if (best && (lead < 0 || rank[lead] > best.rank[lead])) continue;
    best = {
      rank,
      cut: { shifts, hours: cut.hours + t.hours, week, changes: record(cut.changes, t.day, t.from, t.to), changePay: cut.changePay + owed * t.hours },
      next: { perHour, loss, changePay: owed * t.hours, breaks: newBreaks(cut.week, week), change: { day: t.day, from: t.from, to: t.to } },
    };
  }
  return best;
}

/** Every store loses the same share, taken an hour a day from the first openers or the last closers. */
function flatCut(run: Runner, base: Cut, hours: number, ask: Ask): Cut {
  let cut = base;
  let idle = 0;
  for (let day = 0; cut.hours < hours && idle < 7; day = (day + 1) % 7) {
    const options = trims(run.store, cut.shifts).filter((t) => t.day === day && t.hours > 0 && t.hours <= hours - cut.hours
      && (ask.flatFrom === "opening" ? t.to[0] > t.from[0] : t.to[1] < t.from[1]));
    options.sort((a, b) => (ask.flatFrom === "opening" ? a.from[0] - b.from[0] : b.from[1] - a.from[1]));
    if (!options.length || !hoursOf(run.store, day)) { idle++; continue; }
    idle = 0;
    const t = options[0];
    cut = { ...cut, shifts: changeOne(cut.shifts, t.index, ...t.to), hours: cut.hours + t.hours, changes: record(cut.changes, day, t.from, t.to) };
  }
  const owed = insideNotice(run.store, ask.daysAhead) ? CHANGE_PAY * run.store.wage : 0;
  return { ...cut, week: run.week(cut.shifts), changePay: owed * cut.hours };
}

export function makePlan(stores: Store[], std: Standards, ask: Ask, extras: Record<string, Extra> = {}): Plan {
  const added = stores.reduce((h, s) => h + (extras[s.name]?.hours ?? 0), 0);
  const target = ask.hours + added;
  const total = stores.reduce((h, s) => h + paidHours(s.shifts), 0);
  const rows = stores.map((store) => {
    const run = new Runner(store, std);
    const base: Cut = { shifts: tidy(store.shifts), hours: 0, changes: [], week: run.week(store.shifts), changePay: 0 };
    const share = total ? Math.round((2 * target * base.week.paidHours) / total) / 2 : 0;
    const row: StorePlan = { store, extra: extras[store.name] ?? { hours: 0, cost: 0 }, base: base.week, flat: flatCut(run, base, share, ask), plan: base, verdict: "none", stop: "target", next: null };
    return { run, row, done: false };
  });

  let given = 0;
  for (const r of rows) {
    if (!r.row.base.brokenDays.length) continue;
    r.done = true;
    r.row.verdict = r.row.stop = "fix";
  }
  for (;;) {
    // The store that has given the smallest share gives next, so the ask is spread.
    const share = (r: (typeof rows)[number]) => lighter(r.row) / Math.max(1, r.row.base.paidHours - r.row.extra.hours);
    const r = rows.filter((x) => !x.done).sort((a, b) => share(a) - share(b))[0];
    if (!r) break;
    const { row } = r;
    const capLeft = Math.floor(((row.base.paidHours - row.extra.hours) * ask.maxSharePct) / 50) / 2 - lighter(row);
    const left = target - given;
    if (left <= 0 || capLeft < 0.5) {
      r.done = true;
      row.stop = left <= 0 ? "target" : "cap";
      continue;
    }
    const step = cheapest(r.run, row.plan, ask, Math.min(left, capLeft));
    const free = step && step.next.perHour <= 0.005 && !step.next.breaks.length;
    if (step && (free || (ask.acceptPerHour > 0 && step.next.perHour <= ask.acceptPerHour))) {
      given += step.cut.hours - row.plan.hours;
      row.plan = step.cut;
      row.verdict = "gives";
      continue;
    }
    r.done = true;
    row.stop = step ? "price" : cheapest(r.run, row.plan, ask, Infinity) ? (capLeft < left ? "cap" : "target") : "shifts";
    row.next = step?.next ?? null;
  }
  return {
    stores: rows.map((r) => r.row),
    asked: ask.hours,
    flatHours: rows.reduce((h, r) => h + r.row.flat.hours, 0) - added,
    planHours: given - added,
  };
}

/** Wages saved, less change pay, less what repairs cost, less what the store loses because work is left undone. */
export function money(row: StorePlan, cut: Cut) {
  const wages = cut.hours * row.store.wage;
  const loss = cut.week.loss.total - row.base.loss.total;
  return { wages, loss, changePay: cut.changePay, net: wages - loss - cut.changePay - row.extra.cost };
}
