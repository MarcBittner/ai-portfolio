import { SLOTS, type Placed, type Task } from "./types";

/**
 * Places a day's work into half-hour slots. Tasks come in priority order: what is placed for an
 * earlier task is never given up for a later one, it is only moved to another slot.
 *
 * Without "start B when A is finished" this is a flow problem, and adding one half hour at a time
 * along an augmenting path is exact. The order rule is handled by trying every moment at which
 * A can hand over to B and keeping the best day.
 */
export function place(tasks: Task[], people: number[], readers: number): Placed[] {
  const count = tasks.find((t) => t.id === "count");
  if (!count) return bestOrder(tasks, people, readers);
  if (fill(tasks, people, readers).find((t) => t.id === "count")!.placed === count.need) {
    const result = bestOrder(tasks, people, readers);
    if (result.find((t) => t.id === "count")!.placed === count.need) return result;
  }
  // Half a count corrects no stock file, so its hours are better spent on the rest of the day.
  const rest = bestOrder(tasks.filter((t) => t.id !== "count").map((t) => (t.after === "count" ? { ...t, after: undefined } : t)), people, readers);
  return tasks.map((t) => rest.find((r) => r.id === t.id) ?? { ...t, placed: 0, at: new Array(SLOTS).fill(0) });
}

function bestOrder(tasks: Task[], people: number[], readers: number): Placed[] {
  const ceiling = fill(tasks, people, readers);
  const links = tasks.filter((t) => t.after && tasks.some((a) => a.id === t.after));
  if (!links.length) return ceiling;
  let best: Placed[] | null = null;
  const tryFrom = (i: number, bounded: Task[]): boolean => {
    if (i === links.length) {
      const day = fill(bounded, people, readers);
      if (!best || compare(day, best) > 0) best = day;
      return compare(best, ceiling) === 0;
    }
    const before = bounded.find((t) => t.id === links[i].after)!;
    const after = bounded.find((t) => t.id === links[i].id)!;
    // Most days hand over right after A ends in the unlinked plan, so the search starts there.
    const likely = ceiling.find((t) => t.id === before.id)!.at.reduce((m, n, slot) => (n ? slot + 1 : m), after.from);
    const moments = Array.from({ length: Math.max(before.to, after.from) - after.from + 1 }, (_, n) => after.from + n)
      .sort((a, b) => Math.abs(a - likely) - Math.abs(b - likely));
    for (const k of moments) {
      const next = bounded.map((t) =>
        t === before ? { ...t, to: Math.min(t.to, k) } : t === after ? { ...t, from: Math.max(t.from, k) } : t);
      if (tryFrom(i + 1, next)) return true;
    }
    return false;
  };
  tryFrom(0, tasks);
  return best!.map((t, i) => ({ ...t, from: tasks[i].from, to: tasks[i].to }));
}

/** Positive when a places more than b, judged task by task in priority order. */
function compare(a: Placed[], b: Placed[]): number {
  for (let i = 0; i < a.length; i++) if (a[i].placed !== b[i].placed) return a[i].placed - b[i].placed;
  return 0;
}

function fill(tasks: Task[], people: number[], readers: number): Placed[] {
  const day: Placed[] = tasks.map((t) => ({ ...t, placed: 0, at: new Array(SLOTS).fill(0) }));
  const used = new Array(SLOTS).fill(0);
  const reading = new Array(SLOTS).fill(0);
  for (let i = 0; i < day.length; i++) {
    while (day[i].placed < day[i].need && placeOne(i)) day[i].placed++;
  }
  return day;

  function placeOne(first: number): boolean {
    // Breadth first over tasks that need a slot. from[u] says which task pushed u out of which slot.
    const from = new Map<number, { by: number; slot: number } | null>([[first, null]]);
    const queue = [first];
    for (let q = 0; q < queue.length; q++) {
      const u = queue[q];
      const t = day[u];
      for (let s = t.from; s < Math.min(t.to, SLOTS); s++) {
        if (t.at[s] >= t.atOnce) continue;
        const readerFull = t.reader && reading[s] >= readers;
        if (used[s] < people[s] && !readerFull) {
          settle(u, s, from);
          return true;
        }
        for (let v = 0; v < day.length; v++) {
          if (from.has(v) || !day[v].at[s] || (readerFull && !day[v].reader)) continue;
          from.set(v, { by: u, slot: s });
          queue.push(v);
        }
      }
    }
    return false;
  }

  function settle(u: number, s: number, from: Map<number, { by: number; slot: number } | null>) {
    let task: number | null = u;
    let slot = s;
    while (task !== null) {
      add(task, slot, 1);
      const step: { by: number; slot: number } | null = from.get(task)!;
      if (step) {
        add(task, step.slot, -1);
        slot = step.slot;
      }
      task = step ? step.by : null;
    }
  }

  function add(i: number, s: number, n: number) {
    day[i].at[s] += n;
    used[s] += n;
    if (day[i].reader) reading[s] += n;
  }
}
