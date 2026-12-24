import { addWorkdays, nextMonday, weekDays, workdays } from "./dates";
import type { Kind, Need, Piece, Plan, Pledge, Way } from "./types";

// How a plan is judged
// One engineer does one thing at a time, so once the customers and the ways to build are fixed, doing the
// work in order of its dates is the best order there is. A mix of ways therefore works exactly when, at
// every date, the work due by then fits in the build days left after support and hand work.
// A shortcut is a loan: the days to replace it are due at the end of the window, or on the day a customer
// joins who accepts only the proper way. Until then its hand work counts. `solve` finds the mix with the
// fewest engineer days that passes every date, by trying all mixes and cutting off those that cannot win.

const EPS = 1e-7;

export interface Pick { piece: Piece; way: Way; build: number; hand: number; payback: number; due: number; paybackDue: number; users: string[] }
export interface Checkpoint { day: number; date: string; needed: number; available: number }
export interface Solution { cost: number; picks: Pick[]; checkpoints: Checkpoint[] }
export interface Shortage {
  kind: "time" | "hands" | "blocked";
  date: string; needed: number; available: number; customers: string[]; piece?: string;
}

interface Option { pick: Pick; need: number[]; rate: number[]; cost: number }
interface Model { days: number[]; free: number[]; freeRate: number[]; rows: Option[][]; blocked?: Shortage }

const byId = (plan: Plan, id: string) => plan.pieces.find((p) => p.id === id)!;
export const isProper = (w: Way) => w.kind === "proper";
export const canWait = (w: Way) => !isProper(w) && !w.oneWay && w.undo + w.undoPer === 0;

/** For each needed piece: who uses it, from which day, and who accepts only the proper way. */
function demand(plan: Plan) {
  const out = new Map<string, Map<string, { day: number; strict: number }>>();
  const use = (id: string, who: string, day: number, strict: boolean) => {
    const users = out.get(id) ?? out.set(id, new Map()).get(id)!;
    const u = users.get(who) ?? { day: Infinity, strict: Infinity };
    users.set(who, { day: Math.min(u.day, day), strict: strict ? Math.min(u.strict, day) : u.strict });
    for (const base of byId(plan, id).after) use(base, who, day, false);
  };
  for (const p of plan.promises)
    for (const n of p.needs) use(n.piece, p.id, workdays(plan.from, n.by ?? p.date), !!n.strict);
  return out;
}

/** Pieces with everything a piece rests on before it. */
function builtOrder(plan: Plan): Piece[] {
  const seen = new Set<string>(), out: Piece[] = [];
  const visit = (p: Piece) => {
    if (seen.has(p.id)) return;
    seen.add(p.id);
    p.after.forEach((id) => visit(byId(plan, id)));
    out.push(p);
  };
  plan.pieces.forEach(visit);
  return out;
}

function model(plan: Plan): Model {
  const H = workdays(plan.from, plan.until);
  const wanted = demand(plan);
  const days = [...new Set([0, H, ...plan.promises.map((p) => workdays(plan.from, p.date)),
    ...[...wanted.values()].flatMap((u) => [...u.values()].map((x) => x.day))])].filter((d) => d <= H).sort((a, b) => a - b);
  const live = plan.promises.map((p) => workdays(plan.from, p.date));
  const perDay = plan.buildDays / 5, support = plan.support / 5;
  const free = days.map((t) => t * perDay - live.reduce((s, d) => s + support * Math.max(0, t - d), 0));
  const freeRate = days.map((t) => perDay - support * live.filter((d) => d <= t).length);
  let blocked: Shortage | undefined;

  const rows = builtOrder(plan).filter((p) => wanted.has(p.id)).map((piece) => {
    const users = [...wanted.get(piece.id)!.entries()];
    const due = Math.min(...users.map(([, u]) => u.day));
    const strict = Math.min(...users.map(([, u]) => u.strict));
    const proper = piece.ways.find(isProper)!;
    const fixed = piece.done ?? piece.pinned;
    const rowOptions = piece.ways.filter((w) => (fixed ? w.id === fixed : !w.oneWay)
      && (isProper(w) || (w.oneWay ? strict === Infinity : piece.done || strict > due))).map((way): Option => {
      const paybackDue = isProper(way) ? H : Math.min(H, strict);
      const build = piece.done ? 0 : way.days;
      const count = users.filter(([, u]) => u.day < paybackDue || paybackDue === H).length;
      const replaceDays = canWait(way) ? (strict < Infinity ? proper.days : 0) : way.undo + way.undoPer * count;
      const payback = isProper(way) || way.oneWay ? 0 : Math.max(0, replaceDays - (piece.paid ?? 0));
      const handBy = (t: number) =>
        users.reduce((s, [, u]) => s + Math.max(0, Math.min(t, paybackDue) - u.day), 0) * way.load / 5;
      const need = days.map((t) => handBy(t) + (due <= t ? build : 0) + (paybackDue <= t ? payback : 0));
      const rate = days.map((t) => t < paybackDue ? users.filter(([, u]) => u.day <= t).length * way.load / 5 : 0);
      const hand = handBy(H);
      return { need, rate, cost: build + payback + hand,
        pick: { piece, way, build, hand, payback, due, paybackDue, users: users.map(([id]) => id) } };
    });
    if (!rowOptions.length)
      blocked ??= { kind: "blocked", date: addWorkdays(plan.from, strict), needed: 0, available: 0, piece: piece.id,
        customers: users.filter(([, u]) => u.strict === strict).map(([id]) => id) };
    return rowOptions.sort((a, b) => a.cost - b.cost || +!isProper(a.pick.way) - +!isProper(b.pick.way));
  });
  return { days, free, freeRate, rows, blocked };
}

/** Lowest total of `value` over all mixes that pass the first checkpoints: `upTo` on work due, `rates` on weekly hand work. */
function search(m: Model, upTo = m.days.length, rates = m.days.length - 1, value = (o: Option) => o.cost): { value: number; chosen: Option[] } | null {
  if (m.blocked) return null;
  const limits = [...m.free.slice(0, upTo), ...m.freeRate.slice(0, rates)];
  const vec = (o: Option) => [...o.need.slice(0, upTo), ...o.rate.slice(0, rates)];
  const rows = m.rows.map((r) => r.map((o) => ({ o, v: vec(o), c: value(o) })).sort((a, b) => a.c - b.c))
    .sort((a, b) => a[0].o.pick.due - b[0].o.pick.due);
  const n = rows.length, dims = limits.length;
  const restV: number[][] = Array.from({ length: n + 1 }, () => new Array(dims).fill(0));
  const restC = new Array(n + 1).fill(0);
  for (let i = n - 1; i >= 0; i--) {
    for (let d = 0; d < dims; d++) restV[i][d] = restV[i + 1][d] + Math.min(...rows[i].map((x) => x.v[d]));
    restC[i] = restC[i + 1] + Math.min(...rows[i].map((x) => x.c));
  }
  let bestValue = Infinity, chosen: Option[] | null = null;
  const path: Option[] = [], sums = Array.from({ length: n + 1 }, () => new Array(dims).fill(0));
  const walk = (i: number, c: number) => {
    if (c + restC[i] >= bestValue - EPS) return;
    for (let d = 0; d < dims; d++) if (sums[i][d] + restV[i][d] > limits[d] + EPS) return;
    if (i === n) { bestValue = c; chosen = [...path]; return; }
    for (const x of rows[i]) {
      for (let d = 0; d < dims; d++) sums[i + 1][d] = sums[i][d] + x.v[d];
      path[i] = x.o;
      walk(i + 1, c + x.c);
    }
    path.length = i;
  };
  walk(0, 0);
  return chosen && { value: bestValue, chosen: chosen as Option[] };
}

export function solve(plan: Plan): Solution | null {
  const m = model(plan);
  const s = search(m);
  if (!s) return null;
  return {
    cost: s.value, picks: s.chosen.map((o) => o.pick),
    checkpoints: m.days.map((day, k) => ({ day, date: addWorkdays(plan.from, day), available: m.free[k],
      needed: s.chosen.reduce((t, o) => t + o.need[k], 0) })).filter((c) => c.day > 0),
  };
}

/** The first date no mix of ways can pass, with the least work any mix leaves due by then. */
export function shortage(plan: Plan): Shortage | null {
  const m = model(plan);
  if (m.blocked) return m.blocked;
  if (search(m)) return null;
  const on = (day: number) => plan.promises.filter((p) => workdays(plan.from, p.date) === day
    || p.needs.some((n) => n.by && workdays(plan.from, n.by) === day)).map((p) => p.id);
  for (let k = 0; k < m.days.length; k++) {
    const last = m.days.length - 1;
    if (search(m, k + 1, Math.min(k + 1, last))) continue;
    const date = m.days[k] ? addWorkdays(plan.from, m.days[k]) : plan.from;
    const least = search(m, k, k, (o) => o.need[k])!.value;
    if (least > m.free[k] + EPS)
      return { kind: "time", date, needed: least, available: m.free[k], customers: on(m.days[k]) };
    const hands = search(m, k + 1, k, (o) => o.rate[k])!.value * 5;
    return { kind: "hands", date, needed: hands, available: m.freeRate[k] * 5, customers: on(m.days[k]) };
  }
  return null;
}

export interface Bar { piece: Piece; way: Way; kind: Kind | "payback"; days: number; start: number; finish: number; due: number; users: string[] }

/** Work in order of its dates. Positions are working days from the start; support and hand work slow it down. */
export function schedule(plan: Plan, s: Solution): Bar[] {
  const order = builtOrder(plan).map((p) => p.id);
  const H = workdays(plan.from, plan.until);
  const starts = new Map([...demand(plan)].map(([id, users]) => [id, [...users.values()].map((u) => u.day)]));
  const net = Array.from({ length: H }, (_, d) =>
    plan.buildDays / 5 - plan.promises.filter((p) => workdays(plan.from, p.date) <= d).length * plan.support / 5
    - s.picks.reduce((t, x) => t + (d < x.paybackDue ? starts.get(x.piece.id)!.filter((u) => u <= d).length * x.way.load / 5 : 0), 0));
  const jobs = s.picks.flatMap((x) => {
    const base = { piece: x.piece, way: x.way, users: x.users };
    return [
      ...(x.build > 0 ? [{ ...base, kind: x.way.kind as Bar["kind"], days: x.build, due: x.due }] : []),
      ...(x.payback > 0 ? [{ ...base, kind: "payback" as const, days: x.payback, due: x.paybackDue }] : []),
    ];
  }).sort((a, b) => a.due - b.due || +(a.kind === "payback") - +(b.kind === "payback")
    || order.indexOf(a.piece.id) - order.indexOf(b.piece.id));
  let at = 0;
  return jobs.map((j) => {
    const start = at;
    let left = j.days;
    while (left > EPS && at < H) {
      const d = Math.min(H - 1, Math.floor(at + EPS)), room = net[d] * (d + 1 - at);
      if (room > left - EPS) { at += left / net[d]; left = 0; } else { left -= room; at = d + 1; }
    }
    at = Math.round(at * 1e6) / 1e6;
    return { ...j, start, finish: at };
  });
}

/** The promises worth most that can all be kept as given. Signed ones are never given up. */
export function best(plan: Plan): { kept: Pledge[]; solution: Solution } | null {
  const loose = plan.promises.filter((p) => !p.signed);
  const sets = Array.from({ length: 2 ** loose.length }, (_, mask) => {
    const out = new Set(loose.filter((_, i) => mask & (1 << i)).map((p) => p.id));
    return { out, lost: loose.reduce((s, p) => s + (out.has(p.id) ? p.worth : 0), 0) };
  }).sort((a, b) => a.lost - b.lost || a.out.size - b.out.size);
  for (const { out } of sets) {
    const kept = plan.promises.filter((p) => !out.has(p.id));
    const solution = solve({ ...plan, promises: kept });
    if (solution) return { kept, solution };
  }
  return null;
}

export interface Answer {
  kind: "move" | "part" | "several" | "all" | "hands" | "door";
  plan: Plan; price: number;
  promise?: string; piece?: string; date?: string; buildDays?: number; way?: Way; warning?: string;
}

const replace = <T extends { id: string }>(list: T[], id: string, change: (x: T) => T) => list.map((x) => (x.id === id ? change(x) : x));

const moved = (plan: Plan, id: string, date: string): Plan => ({ ...plan, promises: replace(plan.promises, id, (p) => ({
  ...p, date, needs: p.needs.map(({ by, ...n }) => (by && by > date ? { ...n, by } : n)) })) });

/** The earliest later day on which `at` gives a plan that holds. Every day is tried: hand work can make a later day worse. */
function earliest(plan: Plan, after: string, at: (date: string) => Plan) {
  const H = workdays(plan.from, plan.until);
  for (let d = Math.max(1, workdays(plan.from, after) + 1); d <= H; d++) {
    const date = addWorkdays(plan.from, d), next = at(date);
    if (search(model(next))) return { date, plan: next };
  }
  return null;
}

/** Yearly worth that arrives later, in proportion to the working days it waits. */
const priceOf = (plan: Plan, worth: number, from: string, to: string) =>
  worth / 52 * (workdays(plan.from, to) - workdays(plan.from, from)) / 5;

export function pin(plan: Plan, pieceId: string, wayId?: string): Plan {
  return { ...plan, pieces: replace(plan.pieces, pieceId, ({ pinned: _, ...p }) => (wayId ? { ...p, pinned: wayId } : p)) };
}

/** What can be said instead of a plain yes. Each answer is a whole plan that holds. */
export function options(plan: Plan): Answer[] {
  if (solve(plan)) return [];
  const asked: Answer[] = [], signed: Answer[] = [];
  for (const p of plan.promises.filter((x) => workdays(plan.from, x.date) > 0)) {
    const list = p.signed ? signed : asked;
    const whole = earliest(plan, p.date, (d) => moved(plan, p.id, d));
    if (whole) list.push({ kind: "move", promise: p.id, ...whole, price: priceOf(plan, p.worth, p.date, whole.date) });
    if (p.needs.length < 2) continue;
    p.needs.forEach((n: Need, i) => {
      const from = n.by ?? p.date;
      const part = earliest(plan, from, (by) => ({ ...plan, promises: replace(plan.promises, p.id, (x) => ({
        ...x, needs: x.needs.map((y, j) => (j === i ? { ...y, by } : y)) })) }));
      if (part) list.push({ kind: "part", promise: p.id, piece: n.piece, ...part,
        price: priceOf(plan, p.worth / p.needs.length, from, part.date) });
    });
  }
  const cheap = (a: Answer, b: Answer) => a.price - b.price;
  const out = [...asked.sort(cheap), ...signed.sort(cheap)];
  if (!out.length) out.push(...several(plan));

  for (let q = Math.floor(plan.buildDays * 4) + 1; q <= 40; q++) {
    const next = { ...plan, buildDays: q / 4 };
    if (search(model(next))) { out.push({ kind: "hands", plan: next, buildDays: q / 4, price: 0 }); break; }
  }
  const wanted = demand(plan);
  for (const p of plan.pieces.filter((x) => wanted.has(x.id) && !x.done && !x.pinned))
    for (const w of p.ways.filter((x) => x.oneWay)) {
      const next = pin(plan, p.id, w.id);
      if (search(model(next))) out.push({ kind: "door", plan: next, piece: p.id, way: w, warning: w.oneWay, price: 0 });
    }
  return out;
}

/** When no single change helps: keep the best set and give each other promise its earliest date in turn, or move all. */
function several(plan: Plan): Answer[] {
  const base = best(plan);
  if (base) {
    let now: Plan | null = { ...plan, promises: base.kept }, price = 0;
    const rest = plan.promises.filter((p) => !base.kept.includes(p)).sort((a, b) => b.worth - a.worth);
    for (const p of rest) {
      const add: Plan = { ...now, promises: [...now.promises, p] };
      const slot = earliest(add, p.date, (d) => moved(add, p.id, d));
      if (!slot) { now = null; break; }
      now = slot.plan;
      price += priceOf(plan, p.worth, p.date, slot.date);
    }
    if (now) {
      const found = new Map(now.promises.map((p) => [p.id, p]));
      return [{ kind: "several", price, plan: { ...plan, promises: plan.promises.map((p) => found.get(p.id)!) } }];
    }
  }
  const H = workdays(plan.from, plan.until);
  for (let k = 1; k < H; k++) {
    const shift = (d: string) => (workdays(plan.from, d) > 0 ? addWorkdays(plan.from, workdays(plan.from, d) + k) : d);
    const next = { ...plan, promises: plan.promises.map((p) => ({ ...p, date: shift(p.date),
      needs: p.needs.map((n) => (n.by ? { ...n, by: shift(n.by) } : n)) })) };
    if (next.promises.some((p) => p.date > plan.until || p.needs.some((n) => n.by && n.by > plan.until))) break;
    if (search(model(next)))
      return [{ kind: "all", plan: next, price: plan.promises.reduce((s, p) => s + priceOf(plan, p.worth, p.date, shift(p.date)), 0) }];
  }
  return [];
}

export interface Gains { before: number; after: number; available: number; swaps: { piece: Piece; from: Way; to: Way }[] }

/** When only the last date breaks: which pieces the answer builds another way, and what that does to the total. */
export function gains(plan: Plan, answer: Plan): Gains | null {
  const m = model(plan), s = solve(answer), last = m.days.length - 1;
  if (m.blocked || !s) return null;
  const least = search(m, last, last, (o) => o.need[last]);
  if (!least || least.value <= m.free[last] + EPS) return null;
  return { before: least.value, after: s.checkpoints.at(-1)!.needed, available: s.checkpoints.at(-1)!.available, swaps: least.chosen.flatMap(({ pick }) => {
    const to = s.picks.find((x) => x.piece.id === pick.piece.id)!.way;
    return to.id === pick.way.id ? [] : [{ piece: pick.piece, from: pick.way, to }];
  }) };
}

export type Comparison = { extra: number } | { breaks: string } | null;

/** What happens to a plan that holds when one piece is built another way. */
export function compare(plan: Plan, pieceId: string, wayId: string): Comparison {
  const now = solve(plan);
  if (!now) return null;
  const other = pin(plan, pieceId, wayId), s = solve(other);
  return s ? { extra: Math.round((s.cost - now.cost) * 100) / 100 } : { breaks: shortage(other)!.date };
}

/** The same plan next Monday, if this week went as scheduled. */
export function advanceWeek(plan: Plan, bars: Bar[]): Plan {
  const from = nextMonday(plan.from), gone = weekDays(plan.from);
  const pieces = plan.pieces.map((p) => {
    let next: Piece = p;
    for (const b of bars.filter((x) => x.piece.id === p.id && x.start < gone - EPS)) {
      const finished = b.finish <= gone + EPS;
      const worked = finished ? b.days : Math.round(b.days * (gone - b.start) / (b.finish - b.start) * 100) / 100;
      const { pinned: _, paid, ...rest } = next;
      if (b.kind === "payback")
        next = finished ? { ...rest, done: p.ways.find(isProper)!.id } : { ...rest, paid: Math.round(((paid ?? 0) + worked) * 100) / 100 };
      else if (finished) next = { ...rest, ...(paid ? { paid } : {}), done: b.way.id };
      else next = { ...rest, pinned: b.way.id, ways: replace(p.ways, b.way.id, (w) => ({ ...w, days: Math.round((w.days - worked) * 100) / 100 })) };
    }
    return next;
  });
  return { ...plan, from, pieces };
}

/** One piece takes longer than planned. It has been started, so its way stays. */
export function slip(plan: Plan, bar: Bar, by = 1): Plan {
  return { ...plan, pieces: replace(plan.pieces, bar.piece.id, (p) => bar.kind === "payback"
    ? { ...p, paid: (p.paid ?? 0) - by }
    : { ...p, pinned: bar.way.id, ways: replace(p.ways, bar.way.id, (w) => ({ ...w, days: w.days + by })) }) };
}
