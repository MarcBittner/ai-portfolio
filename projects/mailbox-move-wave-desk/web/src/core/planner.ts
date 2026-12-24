import type { Estate } from "./estate";
import { capacity, pilotFloor, review, weights, type Config, type Split, type Waves } from "./rules";

export interface Conflict {
  text: string;
  fix?: { label: string; weekends?: number; dropTogether?: boolean };
}
export type Solution = { waves: Waves; conflicts: [] } | { waves: null; conflicts: Conflict[] };

function random(seed: number) {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export const MAX_WEEKENDS = 200;

/** Fewest weekends that hold everyone still to move, on headcount alone. */
export function fewestWeekends(estate: Estate, cfg: Config): number {
  let left = estate.mailboxes.filter((m) => m.kind === "User" && !(m.address in cfg.done)).length;
  let w = cfg.next - 1;
  if (cfg.later < 1 && left > (cfg.next === 1 ? cfg.pilot : 0)) return Infinity;
  while (left > 0) left -= capacity(cfg, ++w);
  if (estate.mailboxes.some((m) => !(m.address in cfg.done))) w = Math.max(w, cfg.next);
  return Math.max(w, ...Object.values(cfg.notBefore));
}

const some = (names: string[]) => names.slice(0, 3).join(", ") + (names.length > 3 ? ` and ${names.length - 3} more` : "");

interface Node {
  members: string[];
  people: number;
  allowed: number[];
}

function buildNodes(estate: Estate, cfg: Config) {
  const parent = new Map(estate.mailboxes.map((m) => [m.address, m.address]));
  const root = (a: string): string => {
    while (parent.get(a) !== a) {
      parent.set(a, parent.get(parent.get(a)!)!);
      a = parent.get(a)!;
    }
    return a;
  };
  for (const [a, b] of cfg.together) if (parent.has(a) && parent.has(b) && !(a in cfg.done) && !(b in cfg.done)) parent.set(root(a), root(b));

  const byRoot = new Map<string, typeof estate.mailboxes>();
  for (const m of estate.mailboxes) byRoot.set(root(m.address), [...(byRoot.get(root(m.address)) ?? []), m]);
  const nodes: Node[] = [], at = new Map<string, number>(), conflicts: Conflict[] = [], stuck: string[] = [];
  const largest = Math.max(0, ...Array.from({ length: cfg.weekends }, (_, i) => i + 1).filter((w) => w >= cfg.next).map((w) => capacity(cfg, w)));
  for (const group of byRoot.values()) {
    const people = group.filter((m) => m.kind === "User").length;
    const done = cfg.done[group[0].address];
    const allowed = done ? [done] : [];
    if (!done) {
      for (let w = cfg.next; w <= cfg.weekends; w++) {
        if (group.some((m) => (cfg.notBefore[m.address] ?? 0) > w || cfg.blackouts.some((b) => b.weekend === w && b.department === m.department))) continue;
        if (people <= capacity(cfg, w)) allowed.push(w);
      }
    }
    if (!allowed.length) {
      if (people > largest) conflicts.push({ text: `${people} people must move together (${some(group.map((m) => m.name))}), but no open weekend takes more than ${largest}.`, fix: { label: "Undo the last keep-together", dropTogether: true } });
      else stuck.push(...group.map((m) => m.name));
    }
    for (const m of group) at.set(m.address, nodes.length);
    nodes.push({ members: group.map((m) => m.address), people, allowed });
  }
  if (stuck.length) conflicts.push({ text: `No weekend is left for ${some(stuck)}: every open one is closed to them, too small or too early.`, fix: { label: "Add a weekend", weekends: cfg.weekends + 1 } });
  return { nodes, at, conflicts };
}

/**
 * Chooses a weekend for every mailbox so that the lost access-days are lowest.
 * Simulated annealing from several starts, then repeated kicks that send a whole team, or a whole weekend, elsewhere.
 * Every run ends with moves and swaps until none helps. The seeds are fixed: same input, same plan.
 */
export function solve(estate: Estate, cfg: Config, start?: Waves): Solution {
  const need = fewestWeekends(estate, cfg);
  if (!Number.isFinite(need)) return { waves: null, conflicts: [{ text: "Later weekends take nobody, so the move never finishes. Raise the number." }] };
  if (need > MAX_WEEKENDS) return { waves: null, conflicts: [{ text: `At these sizes the move runs to weekend ${need}, and this page plans at most ${MAX_WEEKENDS} weekends. Raise the people per weekend.` }] };
  if (need > cfg.weekends) {
    const left = estate.mailboxes.filter((m) => m.kind === "User" && !(m.address in cfg.done)).length;
    return { waves: null, conflicts: [{ text: `${left} people are still to move. At these sizes that runs to weekend ${need}, and only ${cfg.weekends} are booked.`, fix: { label: `Book ${need} weekends`, weekends: need } }] };
  }
  const { nodes, at, conflicts } = buildNodes(estate, cfg);
  if (conflicts.length) return { waves: null, conflicts };

  const W = cfg.weekends;
  const adj: { to: number; week: number; once: number }[][] = nodes.map(() => []);
  for (const l of estate.links) {
    const a = at.get(l.person)!, b = at.get(l.mailbox)!;
    if (a === b) continue;
    const { perWeek: week, once } = weights(l, cfg.path);
    adj[a].push({ to: b, week, once });
    adj[b].push({ to: a, week, once });
  }
  const cap = Array.from({ length: W + 1 }, (_, w) => (w >= cfg.next ? capacity(cfg, w) : Infinity));
  const floor = pilotFloor(estate, cfg);
  // Steers the search. Over many weekends a saving can still outweigh it, so the last pass checks the limit itself.
  const OVER = 60;
  const EARLY = 0.002;
  /** A mailbox without a person still leans to the front, so rooms do not wander from plan to plan. */
  const early = nodes.map((x) => EARLY * (x.people || 0.1));
  const free = nodes.map((x, i) => (x.allowed.length > 1 ? i : -1)).filter((i) => i >= 0);

  const run = (seed: number, from: Int32Array | null, hot: number, steps: number, room = cap) => {
    const rnd = random(seed);
    const pos = from ? Int32Array.from(from) : Int32Array.from(nodes, (x) => x.allowed[Math.floor(rnd() * x.allowed.length)]);
    const load = new Float64Array(W + 1);
    nodes.forEach((x, i) => (load[pos[i]] += x.people));
    const over = (w: number, l: number) => (Math.max(0, l - room[w]) + (w === 1 ? Math.max(0, floor - l) : 0)) * OVER;
    const linkDelta = (i: number, to: number, skip = -1) => {
      let d = 0;
      const now = pos[i];
      for (const e of adj[i]) {
        if (e.to === skip) continue;
        const p = pos[e.to];
        d += Math.abs(to - p) * e.week + (to === p ? 0 : e.once) - Math.abs(now - p) * e.week - (now === p ? 0 : e.once);
      }
      return d + (to - now) * early[i];
    };
    const moveDelta = (i: number, to: number) => {
      const p = nodes[i].people, now = pos[i];
      return linkDelta(i, to) + over(to, load[to] + p) - over(to, load[to]) + over(now, load[now] - p) - over(now, load[now]);
    };
    // The link between the two swapped nodes keeps its length, so it is left out on both sides.
    const swapDelta = (i: number, j: number) => {
      const a = pos[i], b = pos[j], d = nodes[i].people - nodes[j].people;
      return linkDelta(i, b, j) + linkDelta(j, a, i) + (d ? over(b, load[b] + d) - over(b, load[b]) + over(a, load[a] - d) - over(a, load[a]) : 0);
    };
    const move = (i: number, to: number) => {
      load[pos[i]] -= nodes[i].people;
      load[to] += nodes[i].people;
      pos[i] = to;
    };
    if (free.length) {
      const cool = Math.pow(0.03 / hot, 1 / steps);
      for (let s = 0, t = hot; s < steps; s++, t *= cool) {
        const i = free[Math.floor(rnd() * free.length)];
        if (rnd() < 0.5) {
          const pull = adj[i].length && rnd() < 0.6 ? pos[adj[i][Math.floor(rnd() * adj[i].length)].to] : nodes[i].allowed[Math.floor(rnd() * nodes[i].allowed.length)];
          if (pull === pos[i] || !nodes[i].allowed.includes(pull)) continue;
          const d = moveDelta(i, pull);
          if (d <= 0 || rnd() < Math.exp(-d / t)) move(i, pull);
        } else {
          const j = free[Math.floor(rnd() * free.length)], a = pos[i], b = pos[j];
          if (a === b || !nodes[i].allowed.includes(b) || !nodes[j].allowed.includes(a)) continue;
          const d = swapDelta(i, j);
          if (d <= 0 || rnd() < Math.exp(-d / t)) { move(i, b); move(j, a); }
        }
      }
      // People left over the limit go to the open weekend where they lose least.
      for (let w = cfg.next; w <= W; w++) {
        while (load[w] > cap[w]) {
          let at = -1, to = -1, least = Infinity;
          for (const i of free) if (pos[i] === w && nodes[i].people) for (const v of nodes[i].allowed) {
            if (v === w || load[v] + nodes[i].people > cap[v]) continue;
            const d = linkDelta(i, v) / nodes[i].people;
            if (d < least) { least = d; at = i; to = v; }
          }
          if (at < 0) break;
          move(at, to);
        }
      }
      const fits = (w: number, extra: number) => extra <= 0 || load[w] + extra <= cap[w];
      const swaps = free.length <= 600;
      for (let better = true, pass = 0; better && pass < 50; pass++) {
        better = false;
        for (const i of free) for (const w of nodes[i].allowed) if (w !== pos[i] && fits(w, nodes[i].people) && moveDelta(i, w) < -1e-9) { move(i, w); better = true; }
        if (swaps) for (const i of free) for (const j of free) {
          const a = pos[i], b = pos[j];
          const d = nodes[i].people - nodes[j].people;
          if (i < j && a !== b && fits(b, d) && fits(a, -d) && nodes[i].allowed.includes(b) && nodes[j].allowed.includes(a) && swapDelta(i, j) < -1e-9) { move(i, b); move(j, a); better = true; }
        }
      }
    }
    return pos;
  };
  const total = (pos: Int32Array) => {
    let c = 0;
    const load = new Float64Array(W + 1);
    nodes.forEach((x, i) => {
      load[pos[i]] += x.people;
      c += pos[i] * early[i];
      for (const e of adj[i]) if (e.to > i && pos[e.to] !== pos[i]) c += Math.abs(pos[e.to] - pos[i]) * e.week + e.once;
    });
    let extra = 0;
    for (let w = 1; w <= W; w++) extra += Math.max(0, load[w] - cap[w]);
    return { c: c + (extra + Math.max(0, floor - load[1])) * OVER, extra };
  };

  const hubs = free.filter((i) => adj[i].length >= 2);
  /** Sends one mailbox and its team to another weekend, and as many loosely tied people back. The next run settles it. */
  const kick = (from: Int32Array, rnd: () => number) => {
    const pos = Int32Array.from(from);
    if (rnd() < 0.4) {
      const x = cfg.next + Math.floor(rnd() * (W - cfg.next + 1)), y = cfg.next + Math.floor(rnd() * (W - cfg.next + 1));
      for (const i of free) {
        const w = pos[i] === x ? y : pos[i] === y ? x : pos[i];
        if (nodes[i].allowed.includes(w)) pos[i] = w;
      }
      return pos;
    }
    const hub = hubs[Math.floor(rnd() * hubs.length)], old = pos[hub];
    const to = nodes[hub].allowed[Math.floor(rnd() * nodes[hub].allowed.length)];
    if (to === old) return pos;
    const crew = new Set([hub, ...adj[hub].map((e) => e.to).filter((i) => pos[i] === old && nodes[i].allowed.includes(to))]);
    const tie = (i: number) => adj[i].reduce((s, e) => s + (pos[e.to] === to ? e.week + e.once : 0), 0);
    const back = free.filter((i) => pos[i] === to && nodes[i].people && nodes[i].allowed.includes(old)).map((i) => [tie(i), i]).sort((x, y) => x[0] - y[0]);
    let load = nodes.reduce((s, x, i) => s + (pos[i] === to || crew.has(i) ? x.people : 0), 0);
    crew.forEach((i) => (pos[i] = to));
    for (const [, i] of back) {
      if (load <= cap[to]) break;
      pos[i] = old;
      load -= nodes[i].people;
    }
    return pos;
  };

  const pool: { pos: Int32Array; c: number; extra: number }[] = [];
  const offer = (pos: Int32Array) => pool.push({ pos, ...total(pos) });
  if (start) offer(run(1, Int32Array.from(nodes, (x) => (x.allowed.includes(start[x.members[0]]) ? start[x.members[0]] : x.allowed[0])), 0.05, 1000));
  const people = free.reduce((sum, i) => sum + nodes[i].people, 0);
  const long = Math.min(600_000, Math.max(8_000, free.length * 2500)), short = Math.min(60_000, Math.max(2_000, free.length * 200));
  // A plan for a smaller support desk also fits the real one, and the tighter search often finds a better order of teams.
  let seed = 2;
  for (const tight of [1, 0.97, 0.94, 0.91, 0.88, 0.85, 0.82]) {
    const room = cap.map((c) => (Number.isFinite(c) ? Math.floor(c * tight) : c));
    if (tight < 1 && room.slice(cfg.next).reduce((x, y) => x + y, 0) < people) continue;
    offer(run(seed++, run(seed++, null, 12, long, room), 0.3, short));
  }
  const rnd = random(99);
  let best = pool.sort((x, y) => x.c - y.c)[0];
  for (const lead of hubs.length ? pool.slice(0, 6) : []) {
    let now = lead;
    for (let k = 0; k < 60; k++) {
      const pos = run(seed++, kick(now.pos, rnd), 2, short), next = { pos, ...total(pos) };
      if (next.c < now.c + 4) now = next;
      if (next.c < best.c - 1e-9) best = next;
    }
  }
  if (best.extra > 0) {
    return { waves: null, conflicts: [{ text: `The search found no place for ${best.extra} ${best.extra === 1 ? "person" : "people"} between the closed weekends and keep-together groups.`, fix: { label: "Add a weekend", weekends: W + 1 } }] };
  }
  const waves: Waves = {};
  nodes.forEach((x, i) => x.members.forEach((m) => (waves[m] = best.pos[i])));
  return { waves, conflicts: [] };
}

/** Why the plan leaves this pair apart: what the cheaper way to join them would do. */
export function explain(estate: Estate, cfg: Config, waves: Waves, split: Split): string {
  const { person, mailbox } = split.link;
  const name = (a: string) => estate.mailboxes.find((m) => m.address === a)?.name ?? a;
  const before = review(estate, cfg, waves);
  const tries = [[person, waves[mailbox]], [mailbox, waves[person]]].map(([who, to]) => {
    const w = to as number, box = estate.mailboxes.find((m) => m.address === who)!;
    const where = `${name(box.address)} to weekend ${w}`;
    if (box.address in cfg.done) return { rank: 9, text: `${name(box.address)} has already moved.` };
    if (w < cfg.next) return { rank: 8, text: `Weekend ${w} is over, so ${name(box.address)} cannot join it.` };
    if (cfg.blackouts.some((b) => b.weekend === w && b.department === box.department)) return { rank: 2, text: `${box.department} may not move on weekend ${w}, so ${name(box.address)} cannot join it.` };
    if ((cfg.notBefore[box.address] ?? 0) > w) return { rank: 2, text: `${name(box.address)} was held back and cannot use weekend ${w}.` };
    const kept = cfg.together.find((p) => p.includes(box.address));
    if (kept) return { rank: who === person ? 1 : 1.5, text: `You keep ${name(box.address)} together with ${name(kept[0] === box.address ? kept[1] : kept[0])}, so it stays on weekend ${waves[box.address]}.` };
    const after = review(estate, cfg, { ...waves, [box.address]: w });
    const d = after.cost - before.cost;
    const load = after.weekends[w - 1].people;
    if (d < -1e-6 && box.kind === "User" && load > capacity(cfg, w)) return { rank: 1, text: `Weekend ${w} is full (${capacity(cfg, w)} people). Moving ${where} would push someone else out.` };
    if (d < -1e-6) return { rank: 0, text: `Moving ${where} would save ${(-d).toFixed(1)} access-days.` };
    if (d < 0.05) return { rank: 1, text: `Moving ${where} would only cut something else that costs the same.` };
    return { rank: 1 + d / 1000, text: `Moving ${where} would cost ${d.toFixed(1)} access-days more elsewhere.` };
  });
  return tries.sort((a, b) => a.rank - b.rank)[0].text;
}
