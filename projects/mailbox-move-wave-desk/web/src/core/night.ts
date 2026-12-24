import type { Estate, Link } from "./estate";
import { fewestWeekends, solve } from "./planner";
import { EXTRA_WEEKEND_COST, HOLD_COST, review, weights, type Config, type Waves } from "./rules";

/**
 * Smallest-loss set to hold back when `failed` mailboxes cannot move tonight.
 * Every mailbox of the weekend either goes or stays. A pair that ends on two sides costs its access-days for the
 * week, and each held person costs HOLD_COST. That is a minimum cut, so the answer is exact.
 */
export function smallestHold(estate: Estate, cfg: Config, waves: Waves, failed: string[]): string[] {
  const tonight = estate.mailboxes.filter((m) => waves[m.address] === cfg.next && !(m.address in cfg.done));
  const id = new Map(tonight.map((m, i) => [m.address, i + 2]));
  const STAY = 0, GO = 1, n = tonight.length + 2;
  const INF = 1e9;
  const cap: Map<number, number>[] = Array.from({ length: n }, () => new Map());
  const edge = (a: number, b: number, c: number, back = c) => {
    cap[a].set(b, (cap[a].get(b) ?? 0) + c);
    cap[b].set(a, (cap[b].get(a) ?? 0) + back);
  };
  const node = (a: string) => id.get(a) ?? (a in cfg.done ? GO : STAY);
  for (const l of estate.links) {
    const a = node(l.person), b = node(l.mailbox);
    const w = weights(l, cfg.path);
    if (a !== b && w.perWeek + w.once > 0) edge(a, b, w.perWeek + w.once);
  }
  for (const m of tonight) if (m.kind === "User") edge(id.get(m.address)!, GO, HOLD_COST, 0);
  for (const f of failed) if (id.has(f)) edge(STAY, id.get(f)!, INF, 0);
  for (const [a, b] of cfg.together) if (id.has(a) && id.has(b)) edge(id.get(a)!, id.get(b)!, INF);

  const EPS = 1e-9;
  const search = () => {
    const prev = new Int32Array(n).fill(-1);
    prev[STAY] = STAY;
    const queue = [STAY];
    for (let q = 0; q < queue.length; q++) {
      for (const [to, c] of cap[queue[q]]) if (c > EPS && prev[to] < 0) { prev[to] = queue[q]; queue.push(to); }
    }
    return prev;
  };
  for (;;) {
    const prev = search();
    if (prev[GO] < 0) return tonight.filter((m) => prev[id.get(m.address)!] >= 0).map((m) => m.address);
    let flow = Infinity;
    for (let v = GO; v !== STAY; v = prev[v]) flow = Math.min(flow, cap[prev[v]].get(v)!);
    for (let v = GO; v !== STAY; v = prev[v]) {
      cap[prev[v]].set(v, cap[prev[v]].get(v)! - flow);
      cap[v].set(prev[v], (cap[v].get(prev[v]) ?? 0) + flow);
    }
  }
}

export interface NightOption {
  id: "only" | "group" | "all";
  label: string;
  held: string[];
  heldPeople: number;
  /** Pairs that stop on Monday and were not already going to. */
  newlyLost: Link[];
  cfg: Config;
  waves: Waves | null;
  /** Lost access-days of the whole plan after the later weekends are planned again, plus the cost of telling people and of any extra weekend. */
  total: number;
  problem: string;
}

/** The three things a move lead can do at 2 a.m., each followed through to the last weekend. Best first in `best`. */
export function nightOptions(estate: Estate, cfg: Config, waves: Waves, failed: string[]): { options: NightOption[]; best: NightOption["id"] | null } {
  const tonight = estate.mailboxes.filter((m) => waves[m.address] === cfg.next && !(m.address in cfg.done));
  const planned = new Set(review(estate, cfg, waves).weekends[cfg.next - 1].monday.map((s) => `${s.link.person}|${s.link.mailbox}`));
  const kind = new Map(estate.mailboxes.map((m) => [m.address, m.kind]));
  const make = (id: NightOption["id"], label: string, held: string[]): NightOption => {
    const next = afterNight(cfg, tonight.map((m) => m.address), held);
    next.weekends = Math.max(next.weekends, held.length ? next.next : 0, fewestWeekends(estate, next));
    // A clean night changes nothing that people were already told.
    let solved = held.length ? solve(estate, next, waves) : { waves: { ...waves }, conflicts: [] as { text: string }[] };
    // A closed weekend can leave the held group nowhere to go: book one more before giving up.
    if (!solved.waves) {
      next.weekends++;
      solved = solve(estate, next, waves);
    }
    const heldPeople = held.filter((a) => kind.get(a) === "User").length;
    const result = solved.waves ? review(estate, next, solved.waves) : null;
    const stay = new Set(held);
    return {
      id, label, held, heldPeople, cfg: next, waves: solved.waves,
      newlyLost: estate.links.filter((l) => {
        const moved = (a: string) => a in cfg.done || (waves[a] === cfg.next && !stay.has(a));
        return moved(l.person) !== moved(l.mailbox) && weights(l, cfg.path).perWeek > 0 && (l.days === null || l.days > 0) && !planned.has(`${l.person}|${l.mailbox}`);
      }),
      total: result ? result.cost + heldPeople * HOLD_COST + (next.weekends - cfg.weekends) * EXTRA_WEEKEND_COST : Infinity,
      problem: solved.waves ? "" : (solved.conflicts[0]?.text ?? ""),
    };
  };
  const all = tonight.map((m) => m.address);
  const mustStay = withPartners(cfg, failed.filter((f) => all.includes(f)), all);
  const options = [make("only", "Hold only what failed", mustStay)];
  if (failed.length) {
    const group = smallestHold(estate, cfg, waves, failed);
    if (group.length > mustStay.length) options.push(make("group", "Hold the smallest group", group));
    if (all.length > group.length) options.push(make("all", "Call off the weekend", all));
  }
  const ok = options.filter((o) => o.waves);
  return { options, best: ok.length ? ok.reduce((a, b) => (b.total < a.total - 1e-6 ? b : a)).id : null };
}

/** Keep-together pairs are a promise, so a failed mailbox always holds its partners. */
function withPartners(cfg: Config, held: string[], tonight: string[]): string[] {
  const out = new Set(held);
  for (let size = -1; size !== out.size; ) {
    size = out.size;
    for (const [a, b] of cfg.together) if (tonight.includes(a) && tonight.includes(b) && (out.has(a) || out.has(b))) out.add(a).add(b);
  }
  return [...out];
}

function afterNight(cfg: Config, tonight: string[], held: string[]): Config {
  const done = { ...cfg.done }, notBefore = { ...cfg.notBefore };
  for (const a of tonight) held.includes(a) ? (notBefore[a] = cfg.next + 1) : (done[a] = cfg.next);
  return { ...cfg, done, notBefore, next: cfg.next + 1 };
}
