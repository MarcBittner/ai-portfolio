import { evaluate } from "./evaluate";
import type { CheckId, Project } from "./types";

export const MAX_OPEN = 10;
export type Pins = Record<string, "in" | "out">;

export interface Option { ids: string[]; ok: boolean; fails: CheckId[]; cost: number; must: number; should: number; could: number; reviews: number }
export interface Conflict { check: CheckId; ids: string[] }
export interface Need { id: string; needs: string; check: CheckId }
export interface Out { fails: { check: CheckId; withIds: string[] }[]; toSayYes: { ids: string[]; lost: string[]; gained: string[]; cost: number } | null }
export interface Search { best: Option; tried: number; passing: number; conflicts: Conflict[]; needs: Need[]; out: Record<string, Out> }

/** One Must beats any number of Shoulds, one Should any number of Coulds. Then the lower cost, then fewer reviews. */
function better(a: Option, b: Option): boolean {
  if (a.fails.length !== b.fails.length) return a.fails.length < b.fails.length;
  for (const k of ["must", "should", "could"] as const) if (a[k] !== b[k]) return a[k] > b[k];
  return a.cost !== b.cost ? a.cost < b.cost : a.reviews < b.reviews;
}

const bits = (m: number) => { let n = 0; for (; m; m &= m - 1) n++; return n; };

/** Tries every package of open requests: requests can break each other or make room for each other, so none can be judged alone. */
export function search(p: Project, pins: Pins = {}): Search {
  const rs = p.requests;
  if (rs.length > MAX_OPEN) throw new Error(`The desk weighs up to ${MAX_OPEN} open requests at once. There are ${rs.length}.`);
  const total = 1 << rs.length;
  const names = (m: number) => rs.filter((_, i) => m & (1 << i)).map((r) => r.id);
  const options: Option[] = [];
  for (let m = 0; m < total; m++) {
    const r = evaluate(p, names(m));
    const count = (priority: string) => rs.filter((q, i) => m & (1 << i) && q.priority === priority).length;
    options.push({ ids: r.ids, ok: r.ok, fails: r.checks.filter((c) => !c.ok).map((c) => c.id), cost: r.cost, must: count("Must"), should: count("Should"), could: count("Could"), reviews: r.reviews.length });
  }
  const pick = (allowed: (m: number) => boolean) => {
    let top = -1;
    for (let m = 0; m < total; m++) if (allowed(m) && (top < 0 || better(options[m], options[top]))) top = m;
    return top;
  };
  const pinsOk = (m: number, except = -1) => rs.every((r, i) => i === except || !pins[r.id] || (pins[r.id] === "in") === !!(m & (1 << i)));
  const best = pick((m) => pinsOk(m));

  const conflicts: Conflict[] = [];
  for (let m = 1; m < total; m++) {
    const n = bits(m);
    if (n < 2 || n > 3) continue;
    for (const c of options[m].fails) {
      if (c === "budget") continue;
      if (rs.every((_, i) => !(m & (1 << i)) || !options[m & ~(1 << i)].fails.includes(c))) conflicts.push({ check: c, ids: names(m) });
    }
  }
  const needs: Need[] = [];
  rs.forEach((r, i) => options[1 << i].fails.forEach((c) => rs.forEach((o, j) => {
    if (i !== j && !options[(1 << i) | (1 << j)].fails.includes(c)) needs.push({ id: r.id, needs: o.id, check: c });
  })));

  const out: Search["out"] = {};
  rs.forEach((r, i) => {
    const bit = 1 << i;
    if (best & bit) return;
    const fails = options[best | bit].fails.filter((c) => !options[best].fails.includes(c)).map((check) => {
      let small = best;
      for (let t = 0; t < total; t++) if ((t & best) === t && bits(t) < bits(small) && options[t | bit].fails.includes(check) && !options[t].fails.includes(check)) small = t;
      return { check, withIds: names(small) };
    });
    const alt = pick((m) => !!(m & bit) && options[m].ok && pinsOk(m, i));
    out[r.id] = {
      fails,
      toSayYes: alt < 0 ? null : { ids: names(alt), lost: names(best & ~alt), gained: names(alt & ~best & ~bit), cost: options[alt].cost },
    };
  });
  return { best: options[best], tried: total, passing: options.filter((o) => o.ok).length, conflicts, needs, out };
}
