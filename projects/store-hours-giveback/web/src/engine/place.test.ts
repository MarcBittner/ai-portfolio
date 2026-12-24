import { describe, expect, it } from "vitest";
import { place } from "./place";
import type { Task, TaskId } from "./types";

const task = (id: TaskId, need: number, from: number, to: number, more: Partial<Task> = {}): Task =>
  ({ id, need, from, to, atOnce: 1, reader: false, ...more });
const people = (n: number, from: number, to: number) => Array.from({ length: 48 }, (_, s) => (s >= from && s < to ? n : 0));
const got = (tasks: Task[], cap: number[], readers = 1) =>
  Object.fromEntries(place(tasks, cap, readers).map((t) => [t.id, t.placed]));

describe("placing a day's work", () => {
  it("moves work that can wait so that work with a deadline fits", () => {
    // One person 07:00 to 08:00. Orders could go first, but tags must be done by 07:30.
    expect(got([task("orders", 1, 14, 16), task("tags", 1, 14, 15)], people(1, 14, 16))).toEqual({ orders: 1, tags: 1 });
  });

  it("does not let extra people replace a missing reader", () => {
    // 07:00 to 10:00 is six half hours. One reader: six of eight. The count is worthless unfinished, so none is placed.
    const count = task("count", 8, 14, 20, { reader: true, atOnce: 1 });
    expect(got([count], people(5, 14, 20), 1).count).toBe(0);
    expect(got([{ ...count, atOnce: 2 }], people(5, 14, 20), 2).count).toBe(8);
  });

  it("makes the count and the delivery share one reader", () => {
    // Count fills 07:00 to 10:00. The delivery window 08:00 to 11:00 leaves only 10:00 to 11:00 on the reader.
    const day = [task("count", 6, 14, 20, { reader: true }), task("receive", 3, 16, 22, { reader: true })];
    expect(got(day, people(4, 14, 22), 1)).toEqual({ count: 6, receive: 2 });
    expect(got(day, people(4, 14, 22), 2)).toEqual({ count: 6, receive: 3 });
  });

  it("starts the refill only when the count is finished", () => {
    // One person 07:00 to 09:00: three half hours of count leave one for a refill of two.
    const refill = task("refillAm", 2, 14, 18, { after: "count" });
    const day = place([task("count", 3, 14, 18, { reader: true }), refill], people(2, 14, 18), 1);
    expect(day.map((t) => t.placed)).toEqual([3, 1]);
    expect(day[1].at[17]).toBe(1);
  });

  it("refills from the old list when no count is finished", () => {
    const day = [task("count", 9, 14, 18, { reader: true }), task("refillAm", 2, 14, 18, { after: "count" })];
    expect(got(day, people(1, 14, 18))).toEqual({ count: 0, refillAm: 2 });
  });

  it("matches an exhaustive search on 400 small random days", () => {
    let seed = 7;
    const rnd = (n: number) => (seed = (seed * 48271) % 2147483647) % n;
    for (let i = 0; i < 400; i++) {
      const cap = Array.from({ length: 48 }, (_, s) => (s < 5 ? rnd(3) : 0));
      const readers = 1 + rnd(2);
      const ids: TaskId[] = ["orders", "receive", "putaway"];
      const tasks = ids.map((id) => {
        const from = rnd(4);
        return task(id, 1 + rnd(3), from, from + 1 + rnd(5 - from), {
          atOnce: 1 + rnd(2), reader: rnd(2) === 0, after: id === "putaway" ? "receive" : undefined,
        });
      });
      const placed = place(tasks, cap, readers);
      expect(placed.map((t) => t.placed), JSON.stringify({ tasks, cap: cap.slice(0, 5), readers })).toEqual(best(tasks, cap, readers));
      check(placed, cap, readers);
    }
  });
});

it("matches an exhaustive search when the count, the delivery and both jobs that wait for them share a day", () => {
  let seed = 11;
  const rnd = (n: number) => (seed = (seed * 48271) % 2147483647) % n;
  for (let i = 0; i < 300; i++) {
    const cap = Array.from({ length: 48 }, (_, s) => (s < 5 ? rnd(4) : 0));
    const readers = 1 + rnd(2);
    const window = () => { const from = rnd(3); return [from, from + 2 + rnd(4 - from)] as const; };
    const tasks = [
      task("count", 1 + rnd(3), ...window(), { atOnce: readers, reader: true }),
      task("receive", 1 + rnd(3), ...window(), { atOnce: 2, reader: true }),
      task("refillAm", 1 + rnd(3), ...window(), { atOnce: 3, after: "count" }),
      task("putaway", 1 + rnd(3), ...window(), { atOnce: 2, after: "receive" }),
    ];
    const placed = place(tasks, cap, readers);
    expect(placed.map((t) => t.placed), JSON.stringify({ tasks, cap: cap.slice(0, 5), readers })).toEqual(bestWithCount(tasks, cap, readers));
  }
});

/** As best() below, for four jobs. A count that is not finished is worth nothing and holds nobody up. */
function bestWithCount(tasks: Task[], cap: number[], readers: number): number[] {
  let top = [0, 0, 0, 0];
  for (const counting of [true, false]) {
    const seen = new Set<string>();
    const walk = (s: number, d: number[], refilling: boolean, stowing: boolean) => {
      const key = `${s}|${d}|${refilling}|${stowing}`;
      if (seen.has(key)) return;
      seen.add(key);
      if (s === 5) {
        if (counting && d[0] < tasks[0].need) return;
        const i = d.findIndex((n, j) => n !== top[j]);
        if (i >= 0 && d[i] > top[i]) top = d;
        return;
      }
      const lim = tasks.map((t, i) => (s >= t.from && s < t.to ? Math.min(t.atOnce, t.need - d[i]) : 0));
      if (!counting) lim[0] = 0;
      for (let a = 0; a <= lim[0]; a++) for (let b = 0; b <= lim[1]; b++) for (let c = 0; c <= lim[2]; c++) for (let e = 0; e <= lim[3]; e++) {
        if (a + b + c + e > cap[s] || a + b > readers || (a && (refilling || c)) || (b && (stowing || e))) continue;
        walk(s + 1, [d[0] + a, d[1] + b, d[2] + c, d[3] + e], refilling || c > 0, stowing || e > 0);
      }
    };
    walk(0, [0, 0, 0, 0], false, false);
  }
  return top;
}

function check(tasks: ReturnType<typeof place>, cap: number[], readers: number) {
  for (let s = 0; s < 48; s++) {
    expect(tasks.reduce((n, t) => n + t.at[s], 0)).toBeLessThanOrEqual(cap[s]);
    expect(tasks.reduce((n, t) => n + (t.reader ? t.at[s] : 0), 0)).toBeLessThanOrEqual(readers);
    for (const t of tasks) if (t.at[s]) expect(s >= t.from && s < t.to && t.at[s] <= t.atOnce).toBe(true);
  }
  for (const t of tasks) {
    expect(t.at.reduce((a, b) => a + b, 0)).toBe(t.placed);
    const before = tasks.find((b) => b.id === t.after);
    if (before) {
      const lastBefore = before.at.reduce((m, n, s) => (n ? s : m), -1);
      const first = t.at.findIndex((n) => n > 0);
      if (first >= 0) expect(first).toBeGreaterThan(lastBefore);
    }
  }
}

/** Every possible way to fill the slots one after another; keeps the best result in priority order. */
function best(tasks: Task[], cap: number[], readers: number): number[] {
  let top = tasks.map(() => 0);
  const seen = new Set<string>();
  const walk = (s: number, done: number[], started: boolean) => {
    const key = `${s}|${done}|${started}`;
    if (seen.has(key)) return;
    seen.add(key);
    for (let i = 0; i < done.length; i++) if (done[i] !== top[i]) { if (done[i] > top[i]) top = [...done]; break; }
    if (s === 5) return;
    const lim = tasks.map((t, i) => (s >= t.from && s < t.to ? Math.min(t.atOnce, t.need - done[i]) : 0));
    for (let a = 0; a <= lim[0]; a++) for (let b = 0; b <= lim[1]; b++) for (let c = 0; c <= lim[2]; c++) {
      if (a + b + c > cap[s] || (b && (started || c))) continue;
      if ([a, b, c].reduce((n, x, i) => n + (tasks[i].reader ? x : 0), 0) > readers) continue;
      walk(s + 1, [done[0] + a, done[1] + b, done[2] + c], started || c > 0);
    }
  };
  walk(0, tasks.map(() => 0), false);
  return top;
}
