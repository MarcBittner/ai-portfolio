import { on, hhmm } from "./time";
import { changeOne, insideNotice, Runner, tidy, unplaced } from "./plan";
import { type Shift, type Standards, type Store, type WeekResult } from "./types";

export type FixKind = "move" | "extend" | "add" | "reader" | "skip";

export interface Fix {
  kind: FixKind;
  text: string;
  store: Store;
  week: WeekResult;
  hours: number;
  wages: number;
  oneOff: number;
  /** Change in the week's losses; negative is better. */
  loss: number;
  /** What the week gains after wages, change pay and equipment. */
  net: number;
  fits: boolean;
}

/** Change pay a fix owes. Its other one-off cost, a reader, is charged by the week. */
export const changePay = (f: Fix) => (f.kind === "reader" ? 0 : f.oneOff);

const LONGEST = 19; // nine paid hours and a meal

/** Selling cover, opening and closing come before any other missing work. */
const shortfall = (w: WeekResult) => w.hardShort * 1000 + unplaced(w);

/**
 * Tries every single change a store could make on the days that break, runs the week again for each,
 * and returns the best one of every kind.
 */
export function findFixes(store: Store, std: Standards, daysAhead: number): Fix[] {
  const now = new Runner(store, std);
  const base = now.week(store.shifts);
  const broken = base.brokenDays;
  if (!broken.length) return [];
  const names = on(broken);
  const notice = insideNotice(store, daysAhead);
  const best = new Map<FixKind, { fix: Fix; short: number }>();

  const consider = (kind: FixKind, text: string, next: Store, oneOff: number) => {
    const week = (next.shifts !== store.shifts ? now : new Runner(next, std)).week(next.shifts);
    const hours = week.paidHours - base.paidHours;
    const wages = hours * store.wage;
    const loss = week.loss.total - base.loss.total;
    const fix: Fix = { kind, text, store: next, week, hours, wages, oneOff, loss, net: -loss - wages - oneOff, fits: !week.brokenDays.length };
    const short = shortfall(week);
    if (week.hardShort > base.hardShort || (short >= shortfall(base) && fix.net <= 0)) return;
    const had = best.get(kind);
    if (!had || short < had.short || (short === had.short && fix.net > had.fix.net + 0.005)) best.set(kind, { fix, short });
  };

  const lines = new Map<string, [number, number]>();
  for (const s of store.shifts) if (broken.includes(s.day)) lines.set(`${s.start}-${s.end}`, [s.start, s.end]);
  /** Applies one new pair of times to one person of this line on every broken day that has the line. */
  const everywhere = (from: [number, number], to: [number, number]): { shifts: Shift[]; days: number[] } => {
    let shifts = store.shifts;
    const days: number[] = [];
    for (const d of broken) {
      const i = shifts.findIndex((s) => s.day === d && s.start === from[0] && s.end === from[1]);
      if (i < 0) continue;
      shifts = changeOne(shifts, i, ...to);
      days.push(d);
    }
    return { shifts, days };
  };
  const inside = (a: number, b: number) => a >= store.access && b <= store.lastOut;
  const span = ([a, b]: [number, number]) => `${hhmm(a)}-${hhmm(b)}`;

  for (const from of lines.values()) {
    for (const by of [-6, -4, -2, 2, 4, 6]) {
      const to: [number, number] = [from[0] + by, from[1] + by];
      if (!inside(...to)) continue;
      const { shifts, days } = everywhere(from, to);
      const pay = notice ? days.length * store.wage : 0;
      consider("move", `Move one ${span(from)} shift to ${span(to)} ${on(days)}`, { ...store, shifts }, pay);
    }
    for (const to of [[from[0] - 2, from[1]], [from[0] - 4, from[1]], [from[0], from[1] + 2], [from[0], from[1] + 4]] as [number, number][]) {
      if (!inside(...to) || to[1] - to[0] > LONGEST) continue;
      const { shifts, days } = everywhere(from, to);
      const pay = notice ? days.length * store.wage : 0;
      consider("extend", `Make one ${span(from)} shift ${span(to)} ${on(days)}`, { ...store, shifts }, pay);
    }
  }
  const length = Math.max(8, store.minShift);
  for (let start = store.access; start + length <= store.lastOut; start++) {
    const shifts = tidy([...store.shifts, ...broken.map((day) => ({ day, start, end: start + length, people: 1 }))]);
    consider("add", `Add one ${span([start, start + length])} shift ${names}`, { ...store, shifts }, notice ? broken.length * store.wage : 0);
  }
  consider("reader", `Give the store one more RFID reader (${store.readers + 1} in all)`, { ...store, readers: store.readers + 1 }, std.readerWeekly);
  const uncounted = broken.filter((d) => base.days[d].tasks.some((t) => t.id === "count" && t.placed < t.need));
  if (uncounted.length) {
    consider("skip", `Take the RFID count off the routine ${on(uncounted)}`,
      { ...store, countDays: store.countDays.map((c, d) => c && !uncounted.includes(d)) }, 0);
  }
  return [...best.values()]
    .sort((a, b) => Number(b.fix.fits) - Number(a.fix.fits) || a.short * Number(!a.fix.fits) - b.short * Number(!b.fix.fits) || b.fix.net - a.fix.net)
    .map((b) => b.fix);
}


export interface Repair { store: Store; week: WeekResult; steps: Fix[]; fits: boolean }

/** Takes the best fix again and again until the routine fits or no fix makes the week better. */
export function repair(store: Store, std: Standards, daysAhead: number, most = 12): Repair {
  const steps: Fix[] = [];
  let now = store;
  let week = new Runner(store, std).week(store.shifts);
  while (week.brokenDays.length && steps.length < most) {
    const before = shortfall(week);
    const fix = findFixes(now, std, daysAhead).find((f) => shortfall(f.week) < before);
    if (!fix) break;
    steps.push(fix);
    now = fix.store;
    week = fix.week;
  }
  return { store: now, week, steps, fits: !week.brokenDays.length };
}
