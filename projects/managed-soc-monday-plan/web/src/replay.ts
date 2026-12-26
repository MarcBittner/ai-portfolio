import { addDays, MINUTE, toUtc } from "./time.ts";
import { HOME_ZONE } from "./types.ts";
import type { Shift } from "./types.ts";

export interface Job {
  opened: number;
  severity: number;
  minutes: number;
  usOnly: boolean;
}

/** One analyst on one shift. */
export interface Duty {
  from: number;
  to: number;
  us: boolean;
  onCall: boolean;
}

export interface NightWindow {
  start: number;
  hours: number;
}

/** Every duty that can touch the week that begins on `monday`, from the evening before to a day after. */
export function duties(shifts: Shift[], monday: string): Duty[] {
  const out: Duty[] = [];
  for (const s of shifts) {
    for (let day = -2; day <= 8; day++) {
      if (!s.days[(day + 14) % 7]) continue;
      const from = toUtc(addDays(monday, day), s.start, s.zone);
      for (let head = 0; head < s.heads; head++) out.push({ from, to: from + s.hours * 60 * MINUTE, us: s.us, onCall: false });
    }
  }
  return out;
}

export function nightDuties(night: NightWindow, onCall: boolean, monday: string): Duty[] {
  const out: Duty[] = [];
  for (let day = -1; day <= 8; day++) {
    const from = toUtc(addDays(monday, day), night.start, HOME_ZONE);
    out.push({ from, to: from + night.hours * 60 * MINUTE, us: true, onCall });
  }
  return out;
}

interface Worker extends Duty {
  free: number;
  /** Severity of the alert in hand, or -1 when it may not be interrupted. */
  hand: number;
}

/**
 * Works one queue the way a shift lead would: most severe first, then oldest. An analyst outside the US never takes
 * a US-only alert, and takes the others first so that US analysts stay free. A Critical alert interrupts a Medium or
 * Low one when nobody is free. On call answers only US-only alerts of severity Critical or High, after a delay.
 * `jobs` must be sorted by `opened`. Returns the pick-up time of each job, Infinity when nobody ever takes it.
 */
export function replay(jobs: Job[], staff: Duty[], stretch: number, onCallDelay: number): Float64Array {
  const picked = new Float64Array(jobs.length).fill(Infinity);
  const workers: Worker[] = staff.map((d) => ({ ...d, free: d.from, hand: -1 })).sort((a, b) => a.from - b.from);
  // Eight queues: severity, then open to any site or US-only.
  const queues: number[][] = Array.from({ length: 8 }, () => []);
  const heads = new Array<number>(8).fill(0);
  let arrived = 0;
  let joined = 0;
  let on: Worker[] = [];
  let now = jobs.length ? jobs[0].opened : 0;
  let waiting = 0;

  const choose = (job: Job): Worker | null => {
    let best: Worker | null = null;
    for (const w of on) {
      if (w.free > now || (job.usOnly && !w.us) || (w.onCall && (!job.usOnly || job.severity > 1))) continue;
      if (!best || rank(w, best) < 0) best = w;
    }
    if (best || job.severity !== 0) return best;
    for (const w of on) {
      if (w.onCall || w.hand < 2 || (job.usOnly && !w.us)) continue;
      if (!best || w.hand > best.hand || (w.hand === best.hand && Number(w.us) < Number(best.us))) best = w;
    }
    return best;
  };
  // Desk before on call, other sites before the US, then whoever has been free longest.
  const rank = (a: Worker, b: Worker) => Number(a.onCall) - Number(b.onCall) || Number(a.us) - Number(b.us) || a.free - b.free;

  while (arrived < jobs.length || waiting) {
    while (arrived < jobs.length && jobs[arrived].opened <= now) {
      const j = jobs[arrived];
      queues[j.severity * 2 + Number(j.usOnly)].push(arrived++);
      waiting++;
    }
    while (joined < workers.length && workers[joined].from <= now) on.push(workers[joined++]);
    on = on.filter((w) => w.to > now);

    for (let severity = 0; severity < 4; severity++) {
      const open = severity * 2;
      const stuck = [false, false];
      for (;;) {
        const next = [0, 1].map((k) => (stuck[k] ? undefined : queues[open + k][heads[open + k]]));
        if (next[0] === undefined && next[1] === undefined) break;
        const k = next[0] === undefined || (next[1] !== undefined && next[1] < next[0]) ? 1 : 0;
        const index = next[k]!;
        const job = jobs[index];
        const w = choose(job);
        if (!w) {
          stuck[k] = true;
          continue;
        }
        heads[open + k]++;
        waiting--;
        const at = w.onCall ? now + onCallDelay * MINUTE : now;
        const work = job.minutes * stretch * MINUTE;
        const interrupted = w.free > now;
        picked[index] = at;
        w.free = (interrupted ? w.free : at) + work;
        w.hand = interrupted ? -1 : severity;
      }
    }

    let then = arrived < jobs.length ? jobs[arrived].opened : Infinity;
    if (waiting) {
      if (joined < workers.length) then = Math.min(then, workers[joined].from);
      for (const w of on) if (w.free > now && w.free < w.to) then = Math.min(then, w.free);
    }
    if (then === Infinity) break;
    now = then;
  }
  return picked;
}

export interface CoverCell {
  us: number;
  other: number;
}

/** Fewest analysts on the desk in each Eastern hour of the week, as [day][hour]. */
export function cover(staff: Duty[], monday: string): CoverCell[][] {
  const desk = staff.filter((d) => !d.onCall);
  return Array.from({ length: 7 }, (_, day) =>
    Array.from({ length: 24 }, (_, hour) => {
      let least: CoverCell | null = null;
      for (let quarter = 0; quarter < 4; quarter++) {
        const at = toUtc(addDays(monday, day), hour * 60 + quarter * 15, HOME_ZONE);
        const cell = { us: 0, other: 0 };
        for (const d of desk) if (d.from <= at && at < d.to) cell[d.us ? "us" : "other"]++;
        if (!least || cell.us + cell.other < least.us + least.other) least = cell;
      }
      return least!;
    }),
  );
}

/** The longest daily stretch, in Eastern time, in which at least one day of the week has no US analyst. */
export function nightWindow(shifts: Shift[], monday: string): NightWindow | null {
  const us = duties(shifts.filter((s) => s.us && s.heads > 0), monday);
  const bare = Array.from({ length: 48 }, (_, slot) =>
    Array.from({ length: 7 }, (_, day) => toUtc(addDays(monday, day), slot * 30, HOME_ZONE)).some(
      (at) => !us.some((d) => d.from <= at && at < d.to),
    ),
  );
  if (bare.every(Boolean)) return { start: 0, hours: 24 };
  let best = { start: 0, length: 0 };
  for (let start = 0; start < 48; start++) {
    if (!bare[start] || bare[(start + 47) % 48]) continue;
    let length = 0;
    while (bare[(start + length) % 48]) length++;
    if (length > best.length) best = { start, length };
  }
  return best.length ? { start: best.start * 30, hours: best.length / 2 } : null;
}


