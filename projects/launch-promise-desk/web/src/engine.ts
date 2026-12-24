import { dateOf, dayOf, planStart, weekday } from "./calendar";
import { daysToClose, isReady } from "./evidence";
import type { Board, Capability, Channel, Deal, Move, Skill } from "./types";

export const HORIZON = 300;
/** Late penalties stop growing here. A launch with no date at all is charged the full cap. */
export const PENALTY_CAP_WEEKS = 12;
const FREE = -1;
const OFF = -2;

export type Verdict = "safe" | "tight" | "late" | "blocked";
export type Cause = "own" | "pilot" | "fire" | "other" | "capability" | "product";

export interface Task {
  index: number;
  label: string;
  deal: string | null;
  fire?: string;
  cap?: string;
  kind: "fire" | "own" | "capability" | "product" | "pilot" | "second";
  person: string | null;
  start: number;
  end: number;
  days: number;
  /** The days somebody works on it. Other days between start and end went to earlier bookings or days off. */
  on: number[];
  /** The step that had to finish first. */
  after: number | null;
}

/** A run of days before go-live, and the task that used them. */
export interface ChainStep {
  task: Task;
  cause: Cause;
  from: number;
  days: number;
  /** The person this launch was waiting for, when the days went to somebody else's work. */
  waitingFor: string | null;
}

export interface DealResult {
  id: string;
  name: string;
  stage: Deal["stage"];
  askedDay: number;
  /** Go-live if every estimate holds. */
  planDay: number | null;
  /** Go-live with the overrun margin: the date to give the customer. */
  safeDay: number | null;
  weeksLate: number;
  risk: number;
  verdict: Verdict;
  reason: string;
  causes: Record<Cause, number>;
  chain: ChainStep[];
  assumed: string[];
  /** Parts the first release needs that are not ready today. */
  missing: string[];
  secondRelease: number | null;
  laterItems: string[];
}

export interface Result {
  start: string;
  deals: DealResult[];
  tasks: Task[];
  risk: number;
  moveCost: number;
  total: number;
  people: { id: string; name: string; skill: string; partner: boolean; booked: number; available: number; freeFrom: number; decides: string[] }[];
  warnings: string[];
}

interface Need {
  deal: Deal;
  caps: string[];
  systems: string[];
  laterCaps: string[];
  laterSystems: string[];
  hasLater: boolean;
  assumed: string[];
}

interface Worker {
  id: string;
  name: string;
  skills: Skill[];
  partner: boolean;
}

interface Ready {
  start: string;
  workers: Worker[];
  calendars: Int16Array[];
  caps: Map<string, Capability>;
  needs: Map<string, Need>;
  order: string[];
  moveCost: number;
  board: Board;
}

interface State {
  busy: Int16Array[];
  tasks: Task[];
  caps: Map<string, { day: number; task: number | null } | null>;
}

const mode = (c: Channel) => (c === "voice" ? "voice" : "text");

function needsOf(deal: Deal, board: Board, later: string[], stores: boolean): Need {
  const parts = (languages: string[], channels: Channel[], wanted: string[]) => {
    const systems = [...new Set(wanted)];
    const assumed: string[] = [];
    if (channels.includes("voice") && !systems.includes("telephony")) {
      systems.push("telephony");
      assumed.push("telephony");
    }
    const caps: string[] = [];
    if (deal.hosting === "customer-site") caps.push("host-site");
    else if (stores) caps.push(`host-${deal.market}`);
    for (const l of languages) for (const m of new Set(channels.map(mode))) caps.push(`lang-${l}-${m}`);
    for (const s of systems) caps.push(`sys-${s}`);
    return { caps, systems, assumed };
  };
  const full = parts(deal.languages, deal.channels, deal.systems);
  const first = parts(
    deal.languages.filter((l) => !later.includes(`language:${l}`)),
    deal.channels.filter((c) => !later.includes(`channel:${c}`)),
    deal.systems.filter((s) => !later.includes(`system:${s}`) && !(s === "telephony" && later.includes("channel:voice"))),
  );
  return {
    deal, ...first, hasLater: later.length > 0,
    laterCaps: full.caps.filter((c) => !first.caps.includes(c)),
    laterSystems: full.systems.filter((s) => !first.systems.includes(s)),
  };
}

/** Would the first release still have a language and a channel after moving these parts out? Voice also keeps its telephony. */
function canMove(deal: Deal, later: string[]): boolean {
  if (later.includes("system:telephony") && deal.channels.includes("voice") && !later.includes("channel:voice")) return false;
  return deal.languages.some((l) => !later.includes(`language:${l}`)) && deal.channels.some((c) => !later.includes(`channel:${c}`));
}

const laterFor = (moves: Move[], deal: string) => moves.flatMap((m) => (m.kind === "later" && m.deal === deal ? [m.item] : []));

export function moveCost(board: Board, m: Move): number {
  if (m.kind === "partner") {
    const p = board.partners.find((x) => x.id === m.partner);
    return p ? p.ratePerDay * p.daysPerWeek * p.weeks : 0;
  }
  if (m.kind === "reorder") return 0;
  const d = board.deals.find((x) => x.id === m.deal);
  if (!d) return 0;
  return m.kind === "decline" ? (d.value * d.chance) / 100 : (d.canFollow.find((f) => f.item === m.item)?.price ?? 0);
}

function prepare(board: Board, moves: Move[], readyOn?: { cap: string; day: number }): Ready {
  const start = planStart(board.asOf);
  const workers: Worker[] = [];
  const calendars: Int16Array[] = [];
  const add = (w: Worker, works: (day: number) => boolean) => {
    workers.push(w);
    calendars.push(Int16Array.from({ length: HORIZON }, (_, d) => (works(d) ? FREE : OFF)));
  };
  const wd = weekday(start);
  for (const p of board.people) {
    const away = p.away.map((a) => [dayOf(start, a.from, "next"), dayOf(start, a.to)]);
    add({ ...p, partner: false }, (d) => (wd + d) % 5 < p.daysPerWeek && !away.some(([f, t]) => d >= f && d <= t));
  }
  for (const m of moves) {
    const p = m.kind === "partner" ? board.partners.find((x) => x.id === m.partner) : undefined;
    if (p) add({ id: p.id, name: p.name, skills: [p.skill], partner: true },
      (d) => (wd + d) % 5 < p.daysPerWeek && d >= p.startsInDays && d < p.startsInDays + p.weeks * 5);
  }
  const caps = new Map(board.capabilities.map((c) => [c.id, c]));
  const forced = readyOn && caps.get(readyOn.cap);
  if (readyOn && forced) {
    caps.set(forced.id, readyOn.day <= 0 ? { ...forced, evidence: undefined, ready: true } : { ...forced, productDate: dateOf(start, readyOn.day) });
  }
  const declined = new Set(moves.flatMap((m) => (m.kind === "decline" ? [m.deal] : [])));
  const kept = board.deals.filter((d) => !declined.has(d.id));
  const needs = new Map(kept.map((d) =>
    [d.id, needsOf(d, board, laterFor(moves, d.id), board.markets.find((m) => m.id === d.market)?.inCountry ?? true)]));
  let order = board.order;
  for (const m of moves) if (m.kind === "reorder") order = m.order;
  order = [...new Set([...order, ...kept.map((d) => d.id)])].filter((id) => needs.has(id));
  return { start, workers, calendars, caps, needs, order, board, moveCost: moves.reduce((s, m) => s + moveCost(board, m), 0) };
}

const withMargin = (days: number, pct: number) => Math.ceil(days * (1 + pct / 100) - 1e-9);

/** First free days from `from` on. Earlier bookings keep their days, and the task pauses for them. */
function freeDays(busy: Int16Array, from: number, days: number): number[] | null {
  const on: number[] = [];
  for (let d = from; d < HORIZON; d++) if (busy[d] === FREE && on.push(d) === days) return on;
  return null;
}

type Dep = { day: number; task: number | null };
const latest = (deps: Dep[]): Dep => deps.reduce((a, b) => (b.day > a.day ? b : a), { day: 0, task: null });

function place(r: Ready, s: State, t: Pick<Task, "label" | "deal" | "kind" | "cap" | "fire">, skill: Skill, days: number, dep: Dep): Dep | null {
  if (days <= 0) return dep;
  let best: number[] | null = null;
  let worker = -1;
  r.workers.forEach((w, i) => {
    if (!w.skills.includes(skill)) return;
    const on = freeDays(s.busy[i], dep.day, days);
    if (on && (!best || on[days - 1] < best[days - 1])) {
      best = on;
      worker = i;
    }
  });
  if (!best) return null;
  const on: number[] = best;
  const index = s.tasks.length;
  for (const d of on) s.busy[worker][d] = index;
  const end = on[days - 1] + 1;
  s.tasks.push({ ...t, index, person: r.workers[worker].id, start: on[0], end, days, on, after: dep.task });
  return { day: end, task: index };
}

function wait(s: State, t: Pick<Task, "label" | "deal" | "kind" | "cap">, start: number, end: number, after: number | null): Dep {
  const index = s.tasks.length;
  s.tasks.push({ ...t, index, person: null, start, end, days: end - start, on: [], after });
  return { day: end, task: index };
}

const hasSkill = (r: Ready, skill: Skill) => r.workers.some((w) => w.skills.includes(skill));

/** Why a capability can never arrive, or null when it can. */
function neverArrives(r: Ready, id: string): string | null {
  const c = r.caps.get(id);
  if (!c) return `"${id}" is not in the readiness list, so nobody has said it works`;
  if (isReady(c) || c.productDate) return null;
  if (c.ownDays === null) return `${c.name}: Product has given no date and the region cannot build it`;
  return hasSkill(r, c.skill) ? null : `${c.name}: nobody on the team can do ${c.skill} work`;
}

const copy = (s: State): State => ({ busy: s.busy.map((b) => b.slice()), tasks: s.tasks.slice(), caps: new Map(s.caps) });

function obtain(r: Ready, s: State, id: string, deal: string, dep: Dep, pct: number): Dep | null {
  const known = s.caps.get(id);
  if (known) return known;
  const c = r.caps.get(id);
  if (!c) return null;
  if (isReady(c)) return { day: 0, task: null };
  const product = c.productDate ? Math.max(0, dayOf(r.start, c.productDate, "next")) : null;
  const own = daysToClose(c);
  let built: Dep | null = null;
  let trial = s;
  if (own !== null) {
    trial = copy(s);
    built = place(r, trial, { label: c.name, deal, kind: "capability", cap: id }, c.skill, withMargin(own, pct), dep);
  }
  let got: Dep;
  if (product !== null && (!built || product <= built.day)) {
    got = product === 0 ? { day: 0, task: null } : wait(s, { label: `Product delivers ${c.name}`, deal, kind: "product", cap: id }, 0, product, null);
  } else if (built) {
    s.busy = trial.busy;
    s.tasks = trial.tasks;
    got = built;
  } else return null;
  s.caps.set(id, got);
  return got;
}

/** Books one launch. A launch that can never happen books nothing, so it does not take days from the others. */
function launch(r: Ready, s: State, id: string, pct: number): Dep | { stuck: string } {
  const need = r.needs.get(id)!;
  const { deal } = need;
  const e = r.board.effort;
  for (const c of need.caps) {
    const why = neverArrives(r, c);
    if (why) return { stuck: why };
  }
  for (const [skill, days] of [["scoping", e.scoping], ["platform", e.security], ["integration", e.connect], ["language", e.acceptance]] as const) {
    if (days > 0 && !hasSkill(r, skill)) return { stuck: `Nobody on the team can do ${skill} work` };
  }
  const saved = copy(s);
  const own = (label: string, skill: Skill, days: number, dep: Dep, done = false) =>
    done ? { day: 0, task: null } : place(r, s, { label, deal: id, kind: "own" }, skill, withMargin(days, pct), dep);
  const run = (): Dep | null => {
    const scoped = own("Scoping", "scoping", e.scoping, latest([]), deal.doneSteps.includes("scoping"));
    if (!scoped) return null;
    const got = new Map<string, Dep>();
    for (const c of need.caps) {
      const dep = obtain(r, s, c, id, scoped, pct);
      if (!dep) return null;
      got.set(c, dep);
    }
    const secured = own("Security review", "platform", e.security, scoped, deal.doneSteps.includes("security"));
    if (!secured) return null;
    const hosting = need.caps.filter((c) => c.startsWith("host-")).map((c) => got.get(c)!);
    const parts: Dep[] = [scoped, secured, ...got.values()];
    for (const sys of need.systems) {
      const name = r.caps.get(`sys-${sys}`)?.name ?? sys;
      const done = own(`Connect ${name}`, "integration", e.connect, latest([secured, ...hosting, got.get(`sys-${sys}`)!]));
      if (!done) return null;
      parts.push(done);
    }
    const accepted = own("Acceptance calls", "language", e.acceptance, latest(parts));
    if (!accepted) return null;
    if (e.pilot <= 0) return accepted;
    return wait(s, { label: "Pilot on live traffic", deal: id, kind: "pilot" }, accepted.day, accepted.day + e.pilot, accepted.task);
  };
  const live = run();
  if (live && live.day <= HORIZON) return live;
  Object.assign(s, saved);
  return { stuck: "The work does not fit into the next 60 weeks" };
}

function begin(r: Ready, pct: number, warnings: string[] = []): State {
  const s: State = { busy: r.calendars.map((c) => c.slice()), tasks: [], caps: new Map() };
  for (const f of r.board.fires) {
    const done = place(r, s, { label: `Escalation: ${f.customer}`, deal: null, fire: f.id, kind: "fire" }, f.skill, withMargin(f.days, pct), latest([]));
    if (!done) warnings.push(`Nobody on the team can take the ${f.customer} escalation (${f.skill} work).`);
  }
  return s;
}

function charge(r: Ready, deal: Deal, day: number | null) {
  const asked = dayOf(r.start, deal.askedDate);
  const lateDays = day === null ? PENALTY_CAP_WEEKS * 5 : Math.max(0, day - asked);
  const weeks = Math.ceil(lateDays / 5);
  const risk = deal.stage === "signed"
    ? deal.penaltyPerWeek * Math.min(weeks, PENALTY_CAP_WEEKS)
    : day === null || weeks > deal.toleranceWeeks ? (deal.value * deal.chance) / 100 : 0;
  return { asked, lateDays, weeks, risk };
}

function secondReleases(r: Ready, s: State, live: Map<string, Dep | null>, pct: number): Map<string, number | null> {
  const out = new Map<string, number | null>();
  for (const id of r.order) {
    const need = r.needs.get(id)!;
    const from = live.get(id);
    if (!from || !need.hasLater) continue;
    const parts: Dep[] = [from];
    const saved = copy(s);
    const step = (d: Dep | null) => (d ? (parts.push(d), true) : false);
    const ok = need.laterCaps.every((c) => !neverArrives(r, c) && step(obtain(r, s, c, id, from, pct)))
      && need.laterSystems.every((sys) => step(place(r, s, { label: `Second release: connect ${r.caps.get(`sys-${sys}`)?.name ?? sys}`, deal: id, kind: "second" },
        "integration", withMargin(r.board.effort.connect, pct), latest(parts))))
      && step(place(r, s, { label: "Second release: acceptance", deal: id, kind: "second" }, "language", withMargin(r.board.effort.acceptance / 2, pct), latest(parts)));
    if (!ok) Object.assign(s, saved);
    out.set(id, ok ? latest(parts).day : null);
  }
  return out;
}

/**
 * Walks back from go-live and gives every day to the task that used it. While a step of this launch
 * stands still, the day belongs to whatever its person was doing instead.
 */
function chainOf(r: Ready, s: State, need: Need, last: number | null, liveDay: number): ChainStep[] {
  const causeOf = (task: Task): Cause => {
    const mine = task.cap ? need.caps.includes(task.cap) : task.deal === need.deal.id;
    return task.kind === "fire" ? "fire" : !mine ? "other" : task.kind === "second" ? "own" : task.kind;
  };
  const steps: ChainStep[] = [];
  const add = (task: Task, day: number, waitingFor: string | null) => {
    const top = steps[steps.length - 1];
    if (top && top.task === task && top.waitingFor === waitingFor) {
      top.from = day;
      top.days++;
    } else steps.push({ task, cause: causeOf(task), from: day, days: 1, waitingFor });
  };
  let task = last === null ? null : s.tasks[last];
  for (let day = liveDay - 1; day >= 0 && task; day--) {
    while (task.after !== null && day < s.tasks[task.after].end) task = s.tasks[task.after];
    const worker = r.workers.findIndex((w) => w.id === task!.person);
    const owner = worker < 0 ? task.index : s.busy[worker][day];
    // A day off is counted with the step it interrupted.
    if (owner >= 0 && owner !== task.index) add(s.tasks[owner], day, task.person);
    else add(task, day, null);
  }
  return steps.reverse();
}

function explain(r: Ready, chain: ChainStep[], causes: Record<Cause, number>): string {
  const top = (["fire", "other", "capability", "product"] as const).reduce((a, b) => (causes[b] > causes[a] ? b : a));
  const days = causes[top];
  const plural = (n: number) => `${n} working day${n === 1 ? "" : "s"}`;
  const steps = chain.filter((c) => c.cause === top);
  const list = (xs: string[]) => {
    const u = [...new Set(xs)];
    return u.length > 2 ? `${u.slice(0, 2).join(", ")} and ${u.length - 2} more` : u.join(" and ");
  };
  const who = list(steps.flatMap((c) => c.waitingFor ?? c.task.person ?? []).map((id) => r.workers.find((w) => w.id === id)!.name));
  if (!days) return `Only its own steps: ${plural(causes.own + causes.pilot)}`;
  if (top === "fire") return `${who} spends ${plural(days)} on an escalation first`;
  if (top === "other") {
    return `Waits ${plural(days)} for ${who}, busy with ${list(steps.map((c) => r.board.deals.find((d) => d.id === c.task.deal)?.name ?? "another launch"))}`;
  }
  const names = list(steps.map((c) => r.caps.get(c.task.cap!)?.name ?? c.task.label));
  return top === "product" ? `Waits ${plural(days)} for Product to deliver ${names}` : `Not ready yet: ${names}, ${plural(days)} of work`;
}

const noCauses = (): Record<Cause, number> => ({ own: 0, pilot: 0, fire: 0, other: 0, capability: 0, product: 0 });

export function evaluate(board: Board, moves: Move[] = board.taken, readyOn?: { cap: string; day: number }): Result {
  const r = prepare(board, moves, readyOn);
  const warnings: string[] = [];
  const run = (pct: number, warn: string[]) => {
    const s = begin(r, pct, warn);
    return { s, ends: new Map(r.order.map((id) => [id, launch(r, s, id, pct)])) };
  };
  const safe = run(board.overrunPct, warnings);
  const plan = run(0, []);
  const live = new Map([...safe.ends].map(([id, e]) => [id, "stuck" in e ? null : e]));
  const second = secondReleases(r, safe.s, live, board.overrunPct);
  const deals = r.order.map((id): DealResult => {
    const need = r.needs.get(id)!;
    const end = safe.ends.get(id)!;
    const planned = plan.ends.get(id)!;
    const rawPlan = "stuck" in planned ? null : planned.day;
    const day = "stuck" in end ? null : end.day;
    // A shorter estimate can reshuffle who does what, so the plan can come out later than the margin case.
    const planDay = day === null || rawPlan === null ? rawPlan : Math.min(rawPlan, day);
    const c = charge(r, need.deal, day);
    const chain = "stuck" in end ? [] : chainOf(r, safe.s, need, end.task, end.day);
    const causes = noCauses();
    for (const step of chain) causes[step.cause] += step.days;
    return {
      id, name: need.deal.name, stage: need.deal.stage, askedDay: c.asked, planDay, safeDay: day, weeksLate: c.weeks, risk: c.risk,
      verdict: day === null ? "blocked" : day <= c.asked ? "safe" : planDay !== null && planDay <= c.asked ? "tight" : "late",
      reason: "stuck" in end ? end.stuck : explain(r, chain, causes),
      causes, chain, assumed: need.assumed, missing: need.caps.filter((c) => !r.caps.has(c) || !isReady(r.caps.get(c)!)), secondRelease: second.get(id) ?? null, laterItems: laterFor(moves, id),
    };
  });
  const risk = deals.reduce((sum, d) => sum + d.risk, 0);
  const people = r.workers.map((w, i) => {
    const days = safe.s.busy[i].subarray(0, 30);
    const mine = safe.s.tasks.filter((t) => t.person === w.id);
    return {
      id: w.id, name: w.name, skill: w.skills.join(", "), partner: w.partner,
      booked: days.reduce((n, v) => n + (v >= 0 ? 1 : 0), 0), available: days.reduce((n, v) => n + (v !== OFF ? 1 : 0), 0),
      freeFrom: mine.reduce((m, t) => Math.max(m, t.end), 0),
      decides: deals.filter((d) => d.chain.some((c) => c.waitingFor === w.id)).map((d) => d.id),
    };
  });
  return { start: r.start, deals, tasks: safe.s.tasks, risk, moveCost: r.moveCost, total: risk + r.moveCost, people, warnings };
}

/**
 * A day this launch cannot beat, given what is booked already: every step takes the best free days
 * as if the launch's other steps, and all launches still to come, did not compete for them.
 */
function floorDay(r: Ready, s: State, id: string, pct: number): number | null {
  const { deal, caps, systems } = r.needs.get(id)!;
  const e = r.board.effort;
  const soonest = (skill: Skill, days: number, from: number): number => {
    if (days <= 0) return from;
    let end = HORIZON;
    r.workers.forEach((w, i) => {
      const on = w.skills.includes(skill) ? freeDays(s.busy[i], from, withMargin(days, pct)) : null;
      if (on) end = Math.min(end, on[on.length - 1] + 1);
    });
    return end;
  };
  const ready = new Map<string, number>();
  for (const c of caps) {
    if (neverArrives(r, c)) return null;
    const cap = r.caps.get(c)!;
    const own = daysToClose(cap);
    ready.set(c, s.caps.get(c)?.day ?? (isReady(cap) ? 0 : Math.min(
      cap.productDate ? Math.max(0, dayOf(r.start, cap.productDate, "next")) : HORIZON, own === null ? HORIZON : soonest(cap.skill, own, 0))));
  }
  const scoped = deal.doneSteps.includes("scoping") ? 0 : soonest("scoping", e.scoping, 0);
  const secured = deal.doneSteps.includes("security") ? 0 : soonest("platform", e.security, scoped);
  const hosted = Math.max(secured, ...caps.filter((c) => c.startsWith("host-")).map((c) => ready.get(c)!));
  const connected = systems.map((x) => soonest("integration", e.connect, Math.max(hosted, ready.get(`sys-${x}`)!)));
  return soonest("language", e.acceptance, Math.max(hosted, ...ready.values(), ...connected)) + e.pilot;
}

export interface Order {
  order: string[];
  total: number;
  lateDays: number;
}

/** Signed launches whose date holds today, which advice has to leave intact. */
const signedAndHolding = (board: Board): Set<string> =>
  new Set(board.protectSigned ? evaluate(board).deals.filter((d) => d.stage === "signed" && d.verdict === "safe").map((d) => d.id) : []);

/**
 * Tries every order of launches. Launches already booked never move, so the cost so far plus the least
 * the rest can cost is a floor, and a branch whose floor is no better than the best full order is dropped.
 */
export function bestOrder(board: Board, moves: Move[] = board.taken, ceiling = Infinity, keep = signedAndHolding(board), deadline = Infinity): Order {
  const r = prepare(board, moves);
  const pct = board.overrunPct;
  let best: Order = { order: r.order, total: ceiling, lateDays: Infinity };
  const walk = (s: State, done: string[], left: string[], total: number, late: number) => {
    if (Date.now() >= deadline) return;
    let least = total;
    let leastLate = late;
    for (const id of left) {
      const c = charge(r, r.needs.get(id)!.deal, floorDay(r, s, id, pct));
      if (c.lateDays && keep.has(id)) return;
      least += c.risk;
      leastLate += c.lateDays;
    }
    if (least > best.total || (least === best.total && leastLate >= best.lateDays)) return;
    if (!left.length) {
      best = { order: done, total, lateDays: late };
      return;
    }
    for (const id of left) {
      const next = copy(s);
      const end = launch(r, next, id, pct);
      const c = charge(r, r.needs.get(id)!.deal, "stuck" in end ? null : end.day);
      if (c.lateDays && keep.has(id)) continue;
      walk(next, [...done, id], left.filter((x) => x !== id), total + c.risk, late + c.lateDays);
    }
  };
  walk(begin(r, pct), [], r.order, r.moveCost, 0);
  return best;
}

export const sameMove = (a: Move, b: Move) => JSON.stringify(a) === JSON.stringify(b);

function available(board: Board): Move[] {
  const taken = board.taken;
  const gone = new Set(taken.flatMap((m) => (m.kind === "decline" ? [m.deal] : [])));
  const out: Move[] = [];
  for (const d of board.deals) {
    if (gone.has(d.id)) continue;
    const later = laterFor(taken, d.id);
    for (const f of d.canFollow) if (!later.includes(f.item) && canMove(d, [...later, f.item])) out.push({ kind: "later", deal: d.id, item: f.item });
    if (d.stage === "open") out.push({ kind: "decline", deal: d.id });
  }
  for (const p of board.partners) if (!taken.some((m) => m.kind === "partner" && m.partner === p.id)) out.push({ kind: "partner", partner: p.id });
  return out;
}

export interface Option {
  move: Move;
  cost: number;
  /** Change in total money at risk, the price of the move included. Below zero is better. */
  net: number;
  after: Result;
}

export function singleMoves(board: Board, budgetMs = Infinity): Option[] {
  const now = evaluate(board);
  const options = available(board);
  const order = bestOrder(board, board.taken, Infinity, signedAndHolding(board), Date.now() + budgetMs).order;
  if (evaluate(board, [...board.taken, { kind: "reorder", order }]).total < now.total) options.unshift({ kind: "reorder", order });
  return options.map((move) => {
    const after = evaluate(board, [...board.taken, move]);
    return { move, cost: moveCost(board, move), net: after.total - now.total, after };
  }).sort((a, b) => a.net - b.net);
}

export const MAX_CHANGES = 3;

export interface Package {
  moves: Move[];
  before: number;
  after: number;
  /** What the total would rise by if this one step were left out. */
  worth: number[];
  tried: number;
  /** False when time ran out before every set was tried. */
  finished: boolean;
}

const compatible = (board: Board, moves: Move[]) => board.deals.every((d) => {
  const later = [...laterFor(board.taken, d.id), ...laterFor(moves, d.id)];
  const gone = moves.some((m) => m.kind === "decline" && m.deal === d.id);
  return gone ? !laterFor(moves, d.id).length : canMove(d, later);
});

/** The best set of up to three changes, each tried with every order of launches. */
export function bestPackage(board: Board, budgetMs = Infinity): Package {
  const deadline = Date.now() + budgetMs;
  const now = evaluate(board);
  const singles = available(board);
  const keep = signedAndHolding(board);
  const sets: Move[][] = [[]];
  // Shorter sets come first, so an extra change has to earn its place.
  let grown: number[][] = [[]];
  for (let size = 1; size <= MAX_CHANGES; size++) {
    grown = grown.flatMap((g) => singles.map((_, i) => i).filter((i) => !g.length || i > g[g.length - 1]).map((i) => [...g, i]));
    sets.push(...grown.map((g) => g.map((i) => singles[i])));
  }
  let best = { moves: [] as Move[], order: now.deals.map((d) => d.id), total: now.total };
  let tried = 0;
  for (const set of sets) {
    if (!compatible(board, set)) continue;
    if (Date.now() >= deadline) break;
    const found = bestOrder(board, [...board.taken, ...set], best.total, keep, deadline);
    if (Date.now() < deadline) tried++;
    // Only a real saving justifies another move, or changing the order at all.
    if (found.lateDays < Infinity && found.total < best.total) best = { moves: set, order: found.order, total: found.total };
  }
  const gone = new Set([...board.taken, ...best.moves].flatMap((m) => (m.kind === "decline" ? [m.deal] : [])));
  const current = now.deals.map((d) => d.id).filter((id) => !gone.has(id));
  const moves = [...best.moves];
  // The new order is a move of its own only when the old order would cost more.
  if (evaluate(board, [...board.taken, ...moves]).total > best.total && best.order.join() !== current.join()) moves.push({ kind: "reorder", order: best.order });
  const worth = moves.map((_, i) => evaluate(board, [...board.taken, ...moves.filter((_, j) => j !== i)]).total - best.total);
  return { moves, before: now.total, after: best.total, worth, tried, finished: Date.now() < deadline };
}

export interface Ask {
  cap: string;
  name: string;
  saved: number;
  weeksSooner: number;
  unblocks: string[];
  helps: string[];
  /** Last day a delivery still saves the same money; null when no delivery date changes the money. */
  neededBy: number | null;
}

/** What each missing capability is worth to the region, found by planning again as if Product delivered it. */
export function productAsks(board: Board): Ask[] {
  const now = evaluate(board);
  const wanted = new Set([...prepare(board, board.taken).needs.values()].flatMap((n) => n.caps));
  return board.capabilities.filter((c) => wanted.has(c.id) && !isReady(c)).map((c): Ask => {
    const with0 = evaluate(board, board.taken, { cap: c.id, day: 0 });
    const saved = Math.max(0, now.total - with0.total);
    let neededBy: number | null = null;
    if (saved > 0) for (let day = 0; day < 150 && evaluate(board, board.taken, { cap: c.id, day }).total <= with0.total; day++) neededBy = day;
    const pairs = now.deals.map((d) => ({ d, w: with0.deals.find((x) => x.id === d.id)! }));
    return {
      cap: c.id, name: c.name, saved, neededBy,
      weeksSooner: pairs.reduce((s, { d, w }) => s + (d.safeDay !== null && w.safeDay !== null ? (d.safeDay - w.safeDay) / 5 : 0), 0),
      unblocks: pairs.filter(({ d, w }) => d.safeDay === null && w.safeDay !== null).map(({ d }) => d.id),
      helps: pairs.filter(({ d, w }) => d.safeDay !== null && w.safeDay !== null && w.safeDay < d.safeDay).map(({ d }) => d.id),
    };
  }).sort((a, b) => b.saved - a.saved || b.unblocks.length - a.unblocks.length || b.weeksSooner - a.weeksSooner);
}
