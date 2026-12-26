import { KIND_NAME, KINDS } from "./types";
import { short } from "./dates";
import type { Action, Day, Kind, Kit, Plan, Program, Rules, Venue, Visit } from "./types";

/** Steps each part of the search may take. A search that runs out still answers, marked as not proven. */
const EFFORT = { hands: 40_000, combine: 80_000, leaf: 200_000, crews: 400_000 };

interface Fact {
  what: string;
  date: Day;
}

export function roomFacts(v: Venue, r: Rules): Fact[] {
  return [
    { what: "partner's room date", date: v.room },
    { what: `Facility Impact drawing + ${r.impactLead} days of building work`, date: v.impact + r.impactLead },
    { what: `single line + ${r.singleLineLead} days of electrical work`, date: v.singleLine + r.singleLineLead },
    { what: `network topology + ${r.networkLead} days of cabling`, date: v.network + r.networkLead },
  ];
}

export const roomReady = (v: Venue, r: Rules): Day => Math.max(...roomFacts(v, r).map((f) => f.date));

export const installDays = (v: Venue, r: Rules): number =>
  v.needs.reduce((n, k) => n + r.stepDays[k], 0) + r.commissionDays;

/** Install day on which a kit is first touched. */
export function offset(v: Venue, kind: Kind, r: Rules): number {
  let n = 0;
  for (const k of KINDS) {
    if (k === kind) return n;
    if (v.needs.includes(k)) n += r.stepDays[k];
  }
  return n;
}

export function fits(k: Kit, v: Venue): boolean {
  // A rack is wired to the elevation of one room, so it never moves.
  if (k.kind === "rack") return k.venue === v.id;
  const power = k.power === "any" || v.power === "any" || k.power === v.power;
  return power && k.size >= (k.kind === "projection" ? v.screen : v.seats);
}

export function arrival(k: Kit, p: Program, air: boolean, moved: boolean): Day {
  const base = Math.max(p.today, k.date);
  const transit = k.state === "factory" ? (air || k.air ? p.rules.airDays : p.rules.seaDays) : 0;
  return base + transit + k.added + (moved ? p.rules.moveDays : 0);
}

/** First day after the crew's work; the crew can travel from here even if the manuals hold the opening. */
const doneDay = (v: Venue, start: Day, shift: boolean, r: Rules): Day =>
  start + installDays(v, r) - (shift || v.shift ? r.shiftSaves : 0);

const openDay = (v: Venue, start: Day, shift: boolean, r: Rules): Day => Math.max(doneDay(v, start, shift, r), v.manuals);

const lossAt = (v: Venue, open: Day): number =>
  open <= v.target ? 0 : v.missLoss + (open - v.target) * v.dayLoss;

interface Pick {
  kit: Kit;
  air: boolean;
  moved: boolean;
}
interface Leaf {
  start: Day[];
  picks: Pick[][];
  cost: number;
  bound: number;
}
interface Crewing {
  score: number;
  rows: { v: number; c: number; start: Day; shift: boolean }[];
}

/** Today's plan: every kit, crew and order as it stands. */
export function current(p: Program): Plan {
  const picks = p.venues.map((v) => v.needs.map((kind) => {
    const kit = p.kits.find((k) => k.kind === kind && k.venue === v.id);
    if (!kit) throw new Error(`${v.name} has no ${KIND_NAME[kind].toLowerCase()}`);
    return { kit, air: false, moved: false };
  }));
  const rows: Crewing["rows"] = [];
  for (const [c, crew] of p.crews.entries()) {
    let free = Math.max(crew.free, p.today);
    const own = p.venues.map((v, i) => ({ v, i })).filter((x) => x.v.crew === crew.id).sort((a, b) => a.v.visit - b.v.visit);
    for (const { v, i } of own) {
      const start = Math.max(free, startFrom(v, picks[i], p));
      rows.push({ v: i, c, start, shift: false });
      free = doneDay(v, start, false, p.rules) + p.rules.travelDays;
    }
  }
  return assemble(p, { start: [], picks, cost: 0, bound: 0 }, rows, true);
}

function startFrom(v: Venue, picks: Pick[], p: Program): Day {
  return Math.max(p.today, roomReady(v, p.rules),
    ...picks.map((x) => arrival(x.kit, p, x.air, x.moved) - offset(v, x.kit.kind, p.rules)));
}

function assemble(p: Program, leaf: Leaf, rows: Crewing["rows"], proven: boolean): Plan {
  const { rules: r } = p;
  const actions: Action[] = [];
  const visits: Visit[] = [];
  const air: string[] = [];
  for (const row of [...rows].sort((a, b) => a.v - b.v)) {
    const v = p.venues[row.v];
    const open = openDay(v, row.start, row.shift, r);
    const kits: Visit["kits"] = {};
    for (const x of leaf.picks[row.v]) {
      kits[x.kit.kind] = x.kit.id;
      if (x.moved) actions.push({ id: `move:${x.kit.id}>${v.id}`, type: "move", kit: x.kit.id, venue: v.id, from: x.kit.venue, cost: r.moveCost });
      if (x.air) {
        air.push(x.kit.id);
        actions.push({ id: `air:${x.kit.id}`, type: "air", kit: x.kit.id, venue: v.id, cost: r.airCost[x.kit.kind] });
      }
    }
    const crew = p.crews[row.c];
    if (crew.id !== v.crew) actions.push({ id: `crew:${v.id}`, type: "crew", crew: crew.id, venue: v.id, from: v.crew, cost: r.rebookCost });
    if (row.shift) actions.push({ id: `shift:${v.id}`, type: "shift", venue: v.id, cost: r.shiftCost });
    visits.push({ venue: v.id, crew: crew.id, start: row.start, open, late: Math.max(0, open - v.target), loss: lossAt(v, open), shift: row.shift || v.shift, kits });
  }
  p.crews.forEach((c, i) => {
    if (c.fee > 0 && rows.some((x) => x.c === i)) actions.push({ id: `hire:${c.id}`, type: "hire", crew: c.id, cost: c.fee });
  });
  const spend = actions.reduce((n, a) => n + a.cost, 0);
  const loss = visits.reduce((n, x) => n + x.loss, 0);
  return { visits, air, actions, spend, loss, total: spend + loss, proven };
}

/**
 * Cheapest plan under the program's levers and limit: branch and bound over kits, freight, crews, order and nights.
 * Returns null when no plan opens every held room by its date within the limit.
 * `forbid` holds action ids the plan may not use, which is how the worth of one action is measured.
 */
export const solve = (p: Program, forbid?: ReadonlySet<string>): Plan | null => search(p, forbid).plan;

/** As solve, and says whether every case was tried or ruled out. Only then does a missing plan mean there is none. */
export function search(p: Program, forbid: ReadonlySet<string> = new Set()): { plan: Plan | null; complete: boolean } {
  const { venues, rules: r, levers } = p;
  const limit = p.limit ?? Infinity;
  const asIs = current(p);
  const cap = venues.map((v) => v.hold ? v.target : Infinity);
  // Between plans of equal cost, fewer changes win, then earlier openings. Both weights stay far below one dollar.
  const CHANGE = 1e5;
  const tie = (opens: number) => opens * 1e-7;
  const base = venues.map((v) => startFrom(v, [], p));
  const canShift = (i: number) => levers.shift && !venues[i].shift && !forbid.has(`shift:${venues[i].id}`);
  let complete = true;

  /** Best case for one room when it need not wait for a crew. */
  const least = (i: number, start: Day): number => {
    const v = venues[i];
    const plain = openDay(v, start, false, r);
    const full = plain > cap[i] ? Infinity : lossAt(v, plain);
    if (full === 0 || !canShift(i)) return full;
    const fast = openDay(v, start, true, r);
    return Math.min(full, fast > cap[i] ? Infinity : lossAt(v, fast) + r.shiftCost);
  };

  const holds = asIs.visits.every((x) => x.open <= cap[venues.findIndex((v) => v.id === x.venue)]);
  let best: Plan | null = holds ? asIs : null;
  let bestScore = !holds ? Infinity : asIs.total + tie(asIs.visits.reduce((n, x) => n + x.open - p.today, 0));

  // 1. For each kind, every way to hand out the kits that is not beaten by another way.
  type Hand = { start: Map<number, Day>; picks: Map<number, Pick>; cost: number };
  const hands: Hand[][] = KINDS.map((kind) => {
    let work = 0;
    const rooms = venues.map((_, i) => i).filter((i) => venues[i].needs.includes(kind));
    const pool = p.kits.filter((k) => k.kind === kind);
    const out: Hand[] = [];
    const used = new Set<string>();
    const starts: Day[] = [];
    const picks: Pick[] = [];
    const walk = (n: number, cost: number, bound: number) => {
      if (work++ > EFFORT.hands) { complete = false; return; }
      if (cost > limit || bound === Infinity || cost + bound > bestScore) return;
      if (n === rooms.length) {
        out.push({ cost, start: new Map(rooms.map((i, x) => [i, starts[x]])), picks: new Map(rooms.map((i, x) => [i, picks[x]])) });
        return;
      }
      const i = rooms[n];
      const v = venues[i];
      const options: { pick: Pick; start: Day; cost: number }[] = [];
      for (const kit of pool) {
        if (used.has(kit.id) || !fits(kit, v)) continue;
        const moved = kit.venue !== v.id;
        if (moved && (!levers.move || forbid.has(`move:${kit.id}>${v.id}`))) continue;
        const at = (air: boolean) => Math.max(base[i], arrival(kit, p, air, moved) - offset(v, kind, r));
        const cost0 = moved ? r.moveCost : 0;
        options.push({ pick: { kit, air: false, moved }, start: at(false), cost: cost0 });
        if (kit.state === "factory" && !kit.air && levers.air && !forbid.has(`air:${kit.id}`) && at(true) < at(false)) {
          options.push({ pick: { kit, air: true, moved }, start: at(true), cost: cost0 + r.airCost[kind] });
        }
      }
      for (const o of options.sort((a, b) => a.cost - b.cost || a.start - b.start)) {
        used.add(o.pick.kit.id);
        starts[n] = o.start;
        picks[n] = o.pick;
        walk(n + 1, cost + o.cost, bound + least(i, o.start));
        used.delete(o.pick.kit.id);
      }
    };
    walk(0, 0, 0);
    out.sort((a, b) => a.cost - b.cost);
    const kept: Hand[] = [];
    let compared = 0;
    for (const h of out) {
      if ((compared += kept.length) > EFFORT.hands * 100) { complete = false; break; }
      if (!kept.some((q) => rooms.every((i) => q.start.get(i)! <= h.start.get(i)!))) kept.push(h);
    }
    return kept;
  });

  // 2. Combine the kinds. Two combinations with the same start dates keep only the cheaper.
  const leaves = new Map<string, Leaf>();
  let combined = 0;
  const combine = (n: number, start: Day[], chosen: Hand[], cost: number) => {
    if (combined++ > EFFORT.combine) { complete = false; return; }
    const bound = cost + start.reduce((s, d, i) => s + least(i, d), 0);
    if (cost > limit || bound === Infinity || bound > bestScore) return;
    if (n === KINDS.length) {
      const key = start.join();
      const old = leaves.get(key);
      if (!old || cost < old.cost) {
        const picks = venues.map((_, i) => chosen.flatMap((h) => h.picks.get(i) ?? []));
        leaves.set(key, { start, picks, cost, bound });
      }
      return;
    }
    for (const h of hands[n]) {
      if (combined > EFFORT.combine) return;
      combine(n + 1, start.map((d, i) => Math.max(d, h.start.get(i) ?? d)), [...chosen, h], cost + h.cost);
    }
  };
  combine(0, base, [], 0);

  // 3. Give the rooms to crews in order of start date, most promising combination first.
  const order = (i: number, done: number) => venues.some((w, j) =>
    !(done & (1 << j)) && j !== i && w.crew === venues[i].crew && w.visit < venues[i].visit);
  let placed = 0;
  for (const leaf of [...leaves.values()].sort((a, b) => a.bound - b.bound)) {
    if (leaf.bound > bestScore) break;
    if (placed > EFFORT.crews) { complete = false; break; }
    let work = 0;
    const rows: Crewing["rows"] = [];
    const free = p.crews.map((c) => Math.max(c.free, p.today));
    const hired = p.crews.map((c) => c.fee === 0);
    const place = (done: number, last: Day, spend: number, loss: number, opens: number) => {
      placed++;
      if (work++ > EFFORT.leaf) { complete = false; return; }
      if (spend > limit) return;
      let bound = spend + loss + tie(opens);
      const soonest = Math.max(last, Math.min(...free));
      for (let i = 0; i < venues.length; i++) if (!(done & (1 << i))) bound += least(i, Math.max(leaf.start[i], soonest));
      if (bound >= bestScore) return;
      if (done === (1 << venues.length) - 1) {
        bestScore = bound;
        best = assemble(p, leaf, rows, true);
        return;
      }
      const next: { i: number; c: number; start: Day; shift: boolean; cost: number; changes: number; open: Day; loss: number }[] = [];
      for (let i = 0; i < venues.length; i++) {
        if (done & (1 << i)) continue;
        const v = venues[i];
        for (let c = 0; c < p.crews.length; c++) {
          const own = p.crews[c].id === v.crew;
          if (!own && (!levers.crews || forbid.has(`crew:${v.id}`))) continue;
          if (!levers.crews && order(i, done)) continue;
          if (!hired[c] && (!levers.hire || forbid.has(`hire:${p.crews[c].id}`))) continue;
          const start = Math.max(leaf.start[i], free[c]);
          if (start < last) continue;
          for (const shift of canShift(i) ? [false, true] : [false]) {
            const open = openDay(v, start, shift, r);
            if (open > cap[i]) continue;
            const cost = (own ? 0 : r.rebookCost) + (hired[c] ? 0 : p.crews[c].fee) + (shift ? r.shiftCost : 0);
            const changes = +!own + +!hired[c] + +shift;
            next.push({ i, c, start, shift, cost, changes, open, loss: lossAt(v, open) });
          }
        }
      }
      next.sort((a, b) => a.start - b.start || a.cost + a.loss - b.cost - b.loss);
      for (const x of next) {
        const wasFree = free[x.c];
        const wasHired = hired[x.c];
        free[x.c] = doneDay(venues[x.i], x.start, x.shift, r) + r.travelDays;
        hired[x.c] = true;
        rows.push({ v: x.i, c: x.c, start: x.start, shift: x.shift });
        place(done | (1 << x.i), x.start, spend + x.cost, loss + x.loss, opens + x.open - p.today + x.changes * CHANGE);
        rows.pop();
        free[x.c] = wasFree;
        hired[x.c] = wasHired;
      }
    };
    const changes = leaf.picks.flat().reduce((n, x) => n + +x.moved + +x.air, 0);
    place(0, -Infinity, leaf.cost, 0, changes * CHANGE);
  }
  return { plan: best && { ...best, proven: complete }, complete };
}

/** Turns a plan into the new starting point. Money already decided is not charged again. */
export function approve(p: Program, plan: Plan): Program {
  const q = structuredClone(p);
  for (const x of plan.visits) {
    const v = q.venues.find((w) => w.id === x.venue)!;
    v.crew = x.crew;
    v.shift = x.shift;
    v.visit = 1 + plan.visits.filter((o) => o.crew === x.crew && o.start < x.start).length;
  }
  for (const a of plan.actions) {
    if (a.type === "move") {
      const k = q.kits.find((x) => x.id === a.kit)!;
      k.venue = a.venue;
      k.added += p.rules.moveDays;
    } else if (a.type === "air") {
      q.kits.find((x) => x.id === a.kit)!.air = true;
    } else if (a.type === "hire") {
      q.crews.find((c) => c.id === a.crew)!.fee = 0;
    }
  }
  // A spare that lost its room keeps no claim on it.
  for (const k of q.kits) {
    const x = plan.visits.find((o) => o.venue === k.venue);
    if (x && x.kits[k.kind] !== k.id) k.venue = "";
  }
  q.committed += plan.spend;
  return q;
}

export interface Wait {
  what: string;
  date: Day;
}

/** Everything that holds a room's start, latest first. The first one sets the date. */
export function waits(p: Program, plan: Plan, venueId: string): Wait[] {
  const q = approve(p, plan);
  const v = q.venues.find((x) => x.id === venueId)!;
  const me = plan.visits.find((x) => x.venue === venueId)!;
  const list: Wait[] = roomFacts(v, q.rules).map((f) => ({ what: f.what, date: f.date }));
  for (const kind of v.needs) {
    const k = q.kits.find((x) => x.id === me.kits[kind])!;
    list.push({ what: `${KIND_NAME[kind]} ${k.id}, needed on install day ${offset(v, kind, q.rules) + 1}`, date: arrival(k, q, false, false) - offset(v, kind, q.rules) });
  }
  const before = plan.visits.filter((x) => x.crew === me.crew && x.start < me.start).sort((a, b) => b.start - a.start)[0];
  const crew = q.crews.find((c) => c.id === me.crew)!;
  list.push(before
    ? { what: `${me.crew} finishing ${name(p, before.venue)} and travelling`, date: doneDay(q.venues.find((x) => x.id === before.venue)!, before.start, false, q.rules) + q.rules.travelDays }
    : { what: `${me.crew} being free`, date: crew.free });
  return list.sort((a, b) => b.date - a.date);
}

/** What makes a room open when it does: the manuals if they come out after the work, else what holds its start. */
export function cause(p: Program, plan: Plan, venueId: string): string {
  const v = p.venues.find((x) => x.id === venueId)!;
  const me = plan.visits.find((x) => x.venue === venueId)!;
  return v.manuals > doneDay(v, me.start, me.shift, p.rules)
    ? `the O&M manuals, issued on ${short(v.manuals)}` : waits(p, plan, venueId)[0].what;
}

export const name = (p: Program, id: string): string => p.venues.find((v) => v.id === id)?.name ?? id;

export interface Slack {
  what: string;
  /** days it can slip before the plan loses more money */
  days: number;
  cost: number;
  hits: string[];
}

const LOOK = 45;

/** For one plan that is kept as it is: how far each date can slip, and what the first day too many costs. */
export function slack(p: Program, plan: Plan): Slack[] {
  const q = approve(p, plan);
  const before = current(q);
  const out: Slack[] = [];
  const probe = (what: string, slip: (x: Program, d: number) => void) => {
    for (let d = 1; d <= LOOK; d++) {
      const x = structuredClone(q);
      slip(x, d);
      const after = current(x);
      if (after.loss > before.loss) {
        const hits = after.visits.filter((a, i) => a.loss > before.visits[i].loss).map((a) => a.venue);
        out.push({ what, days: d - 1, cost: after.loss - before.loss, hits });
        return;
      }
    }
  };
  q.kits.forEach((k, i) => {
    if (!k.venue) return;
    const stage = k.state === "factory" ? "acceptance test" : "delivery";
    probe(`${k.id} for ${name(q, k.venue)}: ${stage}`, (x, d) => { x.kits[i].date = Math.max(x.kits[i].date, x.today) + d; });
  });
  q.venues.forEach((v, i) => {
    probe(`${v.name}: partner hands over the room`, (x, d) => { x.venues[i].room += d; });
    if (v.impact >= q.today) probe(`${v.name}: Facility Impact drawing issued`, (x, d) => { x.venues[i].impact += d; });
    if (v.singleLine >= q.today) probe(`${v.name}: single line issued`, (x, d) => { x.venues[i].singleLine += d; });
    if (v.network >= q.today) probe(`${v.name}: network topology issued`, (x, d) => { x.venues[i].network += d; });
    if (v.manuals >= q.today) probe(`${v.name}: O&M manuals issued`, (x, d) => { x.venues[i].manuals += d; });
  });
  return out.sort((a, b) => a.days - b.days || b.cost - a.cost);
}
