import { together, type Knot } from "./knots";
import type { Endpoint } from "./log";

export interface Team {
  contractor: number; inHouse: number; ownShare: number; guardShare: number;
  contractEnd: number; handover: number; watch: number; horizon: number;
  base: number; perWrite: number; perRead: number; feed: number; call: number; event: number;
}
export const TEAM: Team = {
  contractor: 50, inHouse: 24, ownShare: 0.2, guardShare: 0.5, contractEnd: 14, handover: 2, watch: 1, horizon: 40,
  base: 24, perWrite: 8, perRead: 3, feed: 20, call: 10, event: 12,
};
export interface Step { knot: Knot; start: number; built: number; done: number; hours: number; own: number; rewrite: number; bridges: number; bridgeList: string[]; moves: string[]; alone: boolean; tickets: number; guarded: boolean }
export interface Late { knot: Knot; hours: number; would: number; tickets: number; guarded: boolean }
export interface Order { steps: Step[]; left: Late[]; score: number }

const writesOf = (e: Endpoint) => new Set(e.txs.flatMap((t) => t.writes.map((w) => w.table)));

export function rewriteHours(e: Endpoint, t: Team): number {
  const writes = writesOf(e);
  return t.base + t.perWrite * writes.size + t.perRead * e.reads.filter((r) => !writes.has(r.table)).length;
}

/** Tables that somebody must own because a transaction changes them. */
const ownersOf = new WeakMap<Set<string>, { of: Endpoint[]; result: Owners }>();
type Owners = { own: Map<string, Set<string>>; used: Set<string> };
function owners(endpoints: Endpoint[], follows: Set<string>): Owners {
  const seen = ownersOf.get(follows);
  if (seen?.of === endpoints) return seen.result;
  const own = new Map<string, Set<string>>();
  const used = new Set<string>();
  for (const e of endpoints) {
    const mine = new Set(e.txs.flatMap((tx) => together(e, tx, follows).map((w) => w.table)));
    own.set(e.id, mine);
    mine.forEach((t) => used.add(t));
  }
  ownersOf.set(follows, { of: endpoints, result: { own, used } });
  return { own, used };
}

/** An endpoint moves with the first table it changes. One that only reads moves when all it reads has moved. */
function isNew(e: Endpoint, mine: Set<string>, used: Set<string>, moved: Set<string>): boolean {
  if (mine.size) return [...mine].some((t) => moved.has(t));
  const reads = e.reads.map((r) => r.table).filter((t) => used.has(t));
  return reads.length > 0 && reads.every((t) => moved.has(t));
}

/** What the two apps need from each other while these tables live in the new one. */
export function interfaces(endpoints: Endpoint[], follows: Set<string>, moved: Set<string>): Set<string> {
  const { own, used } = owners(endpoints, follows);
  const out = new Set<string>();
  for (const e of endpoints) {
    const mine = own.get(e.id)!, here = isNew(e, mine, used, moved), side = here ? "new" : "old";
    for (const t of mine) if (moved.has(t) !== here) out.add(`call from ${e.id} to change ${t}`);
    for (const t of writesOf(e)) if (!mine.has(t) && moved.has(t) !== here) out.add(`event ${t} to ${here ? "old" : "new"}`);
    for (const r of e.reads) {
      if (mine.has(r.table) || moved.has(r.table) === here) continue;
      out.add(r.fresh ? `call from ${e.id} for ${r.table}` : `feed ${r.table} to ${side}`);
    }
  }
  return out;
}

export function stepHours(endpoints: Endpoint[], follows: Set<string>, moved: Set<string>, knot: Knot, t: Team, before = interfaces(endpoints, follows, moved)) {
  const { own, used } = owners(endpoints, follows);
  const after = new Set([...moved, ...knot.tables]);
  const moves = endpoints.filter((e) => !isNew(e, own.get(e.id)!, used, moved) && isNew(e, own.get(e.id)!, used, after));
  const bridgeList = [...interfaces(endpoints, follows, after)].filter((x) => !before.has(x)).sort();
  const bridges = bridgeList.reduce((n, x) => n + (x.startsWith("feed") ? t.feed : x.startsWith("event") ? t.event : t.call), 0);
  const rewrite = moves.reduce((n, e) => n + rewriteHours(e, t), 0);
  return { rewrite, bridges, bridgeList, moves: moves.map((e) => e.id).sort(), hours: rewrite + bridges };
}

const EXACT = 7;

/** The order that takes the most open tickets out of the old app for the longest time.
    Contractors only build what is finished and watched before their hand-over. */
export function order(endpoints: Endpoint[], follows: Set<string>, all: Knot[], tickets: Map<string, number>, guard: Set<string>, t: Team, fixed = false): Order {
  const worth = new Map(all.map((k) => [k.id, k.endpoints.reduce((n, e) => n + (tickets.get(e) ?? 0) / all.filter((o) => o.endpoints.includes(e)).length, 0)]));
  const guarded = (k: Knot) => k.tables.some((x) => guard.has(x));
  const memo = new Map<string, ReturnType<typeof stepHours>>();
  let known = { name: "-", needs: new Set<string>() };  // what the finished steps already need, the same for each next step
  const hoursOf = (moved: Knot[], k: Knot) => {
    const done = moved.map((m) => m.id).sort().join("|"), name = `${done}>${k.id}`;
    let h = memo.get(name);
    if (!h) {
      const tables = new Set(moved.flatMap((m) => m.tables));
      if (known.name !== done) known = { name: done, needs: interfaces(endpoints, follows, tables) };
      h = stepHours(endpoints, follows, tables, k, t, known.needs); memo.set(name, h); }
    return h;
  };
  const deadline = t.contractEnd - t.handover;

  const attempt = (moved: Knot[], k: Knot, start: number, alone: boolean): Step | null => {
    const h = hoursOf(moved, k);
    const share = alone ? 1 : guarded(k) ? t.guardShare : t.ownShare;
    const own = h.hours * share;
    const weeks = Math.max(own ? own / t.inHouse : 0, own < h.hours ? (h.hours - own) / t.contractor : 0);
    const built = start + weeks, done = built + t.watch;
    if (!Number.isFinite(done) || done > t.horizon || (!alone && done > deadline)) return null;
    return { knot: k, start, built, done, ...h, own, alone, tickets: worth.get(k.id)!, guarded: guarded(k) };
  };

  let best: Order = { steps: [], left: [], score: -1 };
  const go = (moved: Knot[], rest: Knot[], steps: Step[], score: number) => {
    if (score > best.score + 1e-9 || (Math.abs(score - best.score) < 1e-9 && steps.length > best.steps.length)) best = { steps, left: [], score };
    const at = steps.length ? steps[steps.length - 1].built : 0;
    if (score + rest.reduce((n, k) => n + worth.get(k.id)! * (t.horizon - at), 0) < best.score) return;
    for (const k of fixed ? rest.slice(0, 1) : rest) for (const alone of [false, true]) {
      const s = attempt(moved, k, at, alone);
      if (s) go([...moved, k], rest.filter((x) => x !== k), [...steps, s], score + s.tickets * (t.horizon - s.done));
    }
  };
  if (all.length <= EXACT) go([], all, [], 0);
  else {
    // Too many groups to try each order: take the most tickets for each week of work, one after the other.
    let moved: Knot[] = [], steps: Step[] = [], score = 0;
    for (;;) {
      const at = steps.length ? steps[steps.length - 1].built : 0;
      const next = all.filter((k) => !moved.includes(k)).map((k) => attempt(moved, k, at, false) ?? attempt(moved, k, at, true)).filter((s) => s !== null)
        .sort((a, b) => b.tickets / (b.done - at) - a.tickets / (a.done - at))[0];
      if (!next) break;
      moved = [...moved, next.knot]; steps = [...steps, next]; score += next.tickets * (t.horizon - next.done);
    }
    best = { steps, left: [], score };
  }
  const moved = best.steps.map((s) => s.knot);
  const at = best.steps.length ? best.steps[best.steps.length - 1].built : 0;
  best.left = all.filter((k) => !moved.includes(k)).map((k) => {
    const h = hoursOf(moved, k).hours, share = guarded(k) ? t.guardShare : t.ownShare;
    return { knot: k, hours: h, would: at + Math.max((h * share) / t.inHouse, (h * (1 - share)) / t.contractor) + t.watch, tickets: worth.get(k.id)!, guarded: guarded(k) };
  });
  best.score = Math.max(0, best.score);
  return best;
}
