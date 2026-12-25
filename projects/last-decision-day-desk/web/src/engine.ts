/** The program plan as a day-by-day simulation. Day numbers are working days since the plan's start. */

export interface Task {
  id: string;
  initiative: string;
  name: string;
  owner: string;
  team: string;
  /** Working days still needed at the start of the plan, and what was first agreed. */
  days: number;
  was: number;
  after: string[];
  notBefore?: string;
}

export interface Initiative {
  id: string;
  name: string;
  unit: string;
  owner: string;
  strand: string;
  reported: "green" | "amber" | "red";
  launch: string;
  commit: string;
  /** Benefit lost for each week the launch is late, in thousands. */
  weekly_k: number;
  update: string;
}

export interface Option {
  id: string;
  task: string;
  /** cut: take `amount` days of work away. help: work `amount` times as fast. skip: do not wait for `skips`. */
  kind: "cut" | "help" | "skip";
  label: string;
  decider: string;
  /** Working days between the decision and its first effect. */
  lead: number;
  amount: number;
  skips?: string;
  cost_k: number;
  /** Something only one decision can have, such as a spare reviewer. */
  uses?: string;
}

export interface Plan {
  start: string;
  tasks: Task[];
  initiatives: Initiative[];
  options: Option[];
}

export type Event =
  | { kind: "news"; task: string; day: number; add: number; quote?: string }
  | { kind: "decide"; option: string; day: number };

const DAY = 86_400_000;
const HORIZON = 600;
const time = (iso: string) => Date.parse(iso + "T00:00:00Z");

export function dateOf(start: string, index: number): string {
  const weeks = Math.floor(index / 5);
  return new Date(time(start) + (weeks * 7 + (index - weeks * 5)) * DAY).toISOString().slice(0, 10);
}

/** Working-day number of a date. The start is a Monday; a weekend counts as the Friday before it. */
export function indexOf(start: string, iso: string): number {
  const days = Math.round((time(iso) - time(start)) / DAY);
  const weeks = Math.floor(days / 7);
  return weeks * 5 + Math.min(4, days - weeks * 7);
}

function ordered(tasks: Task[]): Task[] {
  const byId = new Map(tasks.map((t) => [t.id, t]));
  const state = new Map<string, 1 | 2>();
  const out: Task[] = [];
  const visit = (t: Task) => {
    if (state.get(t.id) === 2) return;
    if (state.get(t.id) === 1) throw new Error(`${t.name} waits for itself in a circle.`);
    state.set(t.id, 1);
    for (const id of t.after) {
      const before = byId.get(id);
      if (!before) throw new Error(`${t.name} waits for ${id}, which is not in the plan.`);
      visit(before);
    }
    state.set(t.id, 2);
    out.push(t);
  };
  tasks.forEach(visit);
  return out;
}

interface Compiled {
  tasks: Task[];
  at: Map<string, number>;
  after: number[][];
  from: number[];
}
const compiled = new WeakMap<Plan, Compiled>();

/** The plan in working order, sorted once: the search runs it thousands of times. */
function compile(plan: Plan): Compiled {
  let c = compiled.get(plan);
  if (!c) {
    const tasks = ordered(plan.tasks);
    const at = new Map(tasks.map((t, i) => [t.id, i]));
    c = {
      tasks, at, after: tasks.map((t) => t.after.map((b) => at.get(b)!)),
      from: tasks.map((t) => (t.notBefore ? indexOf(plan.start, t.notBefore) : 0)),
    };
    compiled.set(plan, c);
  }
  return c;
}

/** Finish day of each task. */
export function run(plan: Plan, events: Event[]): Map<string, number> {
  const { tasks, at, after: inputs, from } = compile(plan);
  const after = inputs.slice();
  const left = tasks.map((t) => t.days);
  const speed = tasks.map(() => 1);
  const finish = tasks.map(() => -Infinity);
  const effects = events.map((e) => {
    if (e.kind === "news") return { day: e.day, task: at.get(e.task)!, news: e.add, option: undefined };
    const o = plan.options.find((x) => x.id === e.option)!;
    return { day: e.day + o.lead, task: at.get(o.task)!, news: 0, option: o };
  });

  let open = tasks.map((_, i) => i);
  for (let d = 0; open.length; d++) {
    if (d > HORIZON) throw new Error("The plan does not end within two years.");
    for (const { day, task, news, option } of effects) {
      if (day !== d) continue;
      if (!option) left[task] = Math.max(0, left[task] + news);
      else if (option.kind === "cut") left[task] = Math.max(0, left[task] - option.amount);
      else if (option.kind === "help") speed[task] = Math.max(speed[task], option.amount);
      else after[task] = after[task].filter((b) => b !== at.get(option.skips!));
    }
    let closed = false;
    for (const i of open) {
      if (d < from[i] || after[i].some((b) => finish[b] === -Infinity || finish[b] >= d)) continue;
      if (left[i] <= 1e-9) finish[i] = d - 1;
      else {
        left[i] -= speed[i];
        if (left[i] <= 1e-9) finish[i] = d;
      }
      closed ||= finish[i] !== -Infinity;
    }
    if (closed) open = open.filter((i) => finish[i] === -Infinity);
  }
  return new Map(tasks.map((t, i) => [t.id, finish[i]]));
}

/** Working days after the promised date; zero or less is on time. */
export function lateness(plan: Plan, events: Event[]): Map<string, number> {
  const finish = run(plan, events);
  return new Map(plan.initiatives.map((i) => [i.id, finish.get(i.launch)! - indexOf(plan.start, i.commit)]));
}

function delayCost(plan: Plan, late: Map<string, number>): number {
  return plan.initiatives.reduce((sum, i) => sum + (Math.max(0, late.get(i.id)!) * i.weekly_k) / 5, 0);
}

const decided = (events: Event[]) => new Set(events.flatMap((e) => (e.kind === "decide" ? [e.option] : [])));

export interface Best {
  options: string[];
  late: Map<string, number>;
  /** Cost of the delays that remain plus the cost of these decisions. */
  cost_k: number;
}

/** Tries each allowed set of open decisions, all taken on the same day, and keeps the cheapest year. */
export function best(plan: Plan, events: Event[], day: number): Best {
  const taken = decided(events);
  const used = new Set(plan.options.filter((o) => taken.has(o.id) && o.uses).map((o) => o.uses));
  const open = plan.options.filter((o) => !taken.has(o.id) && !(o.uses && used.has(o.uses)));
  let winner: Best | null = null;
  for (let mask = 0; mask < 1 << open.length; mask++) {
    const set = open.filter((_, i) => mask & (1 << i));
    const scarce = set.flatMap((o) => (o.uses ? [o.uses] : []));
    if (new Set(scarce).size < scarce.length) continue;
    const late = lateness(plan, [...events, ...set.map((o) => ({ kind: "decide" as const, option: o.id, day }))]);
    const cost_k = delayCost(plan, late) + set.reduce((s, o) => s + o.cost_k, 0);
    if (!winner || cost_k < winner.cost_k - 1e-9 || (cost_k < winner.cost_k + 1e-9 && set.length < winner.options.length)) {
      winner = { options: set.map((o) => o.id), late, cost_k };
    }
  }
  return winner!;
}

/**
 * The last day for each decision of the set, or null for one that no longer saves a date. All move one day later in turn
 * while each date that the set keeps still holds, so the days are safe together and not only one by one.
 */
export function lastDays(plan: Plan, events: Event[], set: string[], today: number): Map<string, number | null> {
  const late = (days: [string, number][]) => lateness(plan, [...events, ...days.map(([option, day]) => ({ kind: "decide" as const, option, day }))]);
  const days = new Map(set.map((o) => [o, today]));
  const now = late([...days]);
  const kept = plan.initiatives.filter((i) => now.get(i.id)! <= 0);
  const breaks = (d: [string, number][]) => {
    const l = late(d);
    return kept.some((i) => l.get(i.id)! > 0);
  };
  const saving = set.filter((o) => breaks([...days].filter(([x]) => x !== o)));
  for (let open = saving; open.length;) {
    open = open.filter((o) => {
      const next = days.get(o)! + 1;
      if (next > today + HORIZON / 2 || breaks([...days].map(([x, d]) => [x, x === o ? next : d]))) return false;
      days.set(o, next);
      return true;
    });
  }
  return new Map(set.map((o) => [o, saving.includes(o) ? days.get(o)! : null]));
}

/** Days of work to add to (or take from) a task today so that it ends on day `to`; null when the plan cannot end it then. */
export function fit(plan: Plan, events: Event[], task: string, day: number, to: number): number | null {
  const ends = (add: number) => {
    try {
      return run(plan, [...events, { kind: "news", task, day, add }]).get(task)!;
    } catch {
      return Infinity;
    }
  };
  let low = -HORIZON, high = HORIZON * 10;
  while (low < high) {
    const mid = Math.floor((low + high) / 2);
    if (ends(mid) >= to) high = mid;
    else low = mid + 1;
  }
  return ends(low) === to ? low : null;
}

/** What the year costs when everybody waits with the open decisions, for each day from today on. */
export function waiting(plan: Plan, events: Event[], today: number, days: number): number[] {
  return Array.from({ length: days + 1 }, (_, i) => Math.round(best(plan, events, today + i).cost_k * 100) / 100);
}

/** The run of work that sets an initiative's launch date, first task first. */
export function chain(plan: Plan, events: Event[], initiative: string): Task[] {
  const finish = run(plan, events);
  const byId = new Map(plan.tasks.map((t) => [t.id, t]));
  const skipped = new Set(events.flatMap((e) => {
    const o = e.kind === "decide" ? plan.options.find((x) => x.id === e.option) : undefined;
    return o?.kind === "skip" ? [`${o.task}<${o.skips}`] : [];
  }));
  const out: Task[] = [];
  let at = byId.get(plan.initiatives.find((i) => i.id === initiative)!.launch);
  while (at) {
    out.unshift(at);
    const t: Task = at;
    const before = t.after.filter((b) => !skipped.has(`${t.id}<${b}`)).sort((x, y) => finish.get(y)! - finish.get(x)!)[0];
    if (before && t.notBefore && indexOf(plan.start, t.notBefore) > finish.get(before)! + 1) break;
    at = before ? byId.get(before) : undefined;
  }
  return out;
}
