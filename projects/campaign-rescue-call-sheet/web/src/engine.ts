import { addDays, addWorkdays, daysBetween, subWorkdays } from "./dates";
import type { Campaign, Lane, Move, Option, Plan, Portfolio, Rules, TeamHours } from "./types";

/** Two weeks with fewer results than this say nothing about cost. */
export const MIN_WEEKLY_ACTIONS = 15;
const STEP = 100;
const EPS = 1e-6;

export const daysLeft = (c: Campaign, today: string) => Math.max(0, daysBetween(today, c.release));
export const proven = (l: Lane) => l.weeklyActions >= MIN_WEEKLY_ACTIONS && l.weeklySpend > 0;

/** Cost per action. A lane with too few results counts at the campaign's average, or its own cost if that is worse. */
export function costPer(c: Campaign, l: Lane): number {
  const own = l.weeklyActions > 0 ? l.weeklySpend / l.weeklyActions : Infinity;
  if (proven(l)) return own;
  const known = c.lanes.filter((x) => x.work !== "Community" && proven(x));
  if (!known.length) return own;
  const sum = (key: "weeklySpend" | "weeklyActions") => known.reduce((s, x) => s + x[key], 0);
  return Math.max(own, sum("weeklySpend") / sum("weeklyActions"));
}

const planned = (l: Lane) => l.moneyOpen + l.moneyBooked;
const spendable = (l: Lane, days: number) => Math.min(planned(l), (l.weeklyCeiling * days) / 7);

export function laneForecast(c: Campaign, l: Lane, today: string): number {
  const days = daysLeft(c, today);
  if (l.work === "Community") return (l.weeklyActions * c.lateLift * days) / 7;
  const cost = costPer(c, l);
  return cost > 0 && cost < Infinity ? spendable(l, days) / cost : 0;
}

export const forecast = (c: Campaign, today: string) => c.toDate + c.lanes.reduce((sum, l) => sum + laneForecast(c, l, today), 0);

export function laneWindow(c: Campaign, l: Lane, rules: Rules, call: string) {
  const needs = c.approvalDays + (l.work === "Community" ? 0 : rules.work[l.work].days);
  const live = addWorkdays(call, needs);
  return {
    live,
    liveDays: Math.max(0, daysBetween(live, c.release)),
    lastDay: subWorkdays(addDays(c.release, -rules.minLiveDays), needs),
  };
}

/** Extra money a lane can take at today's cost, on top of what is already planned in it. */
export function room(c: Campaign, l: Lane, rules: Rules, today: string, call = today): number {
  const { liveDays } = laneWindow(c, l, rules, call);
  const days = daysLeft(c, today);
  if (l.work === "Community" || liveDays < rules.minLiveDays || !days) return 0;
  return Math.max(0, (l.weeklyCeiling * liveDays) / 7 - (planned(l) * liveDays) / days);
}

/** Money that can still leave a lane: a lane keeps spending until the client has approved. */
export function movable(c: Campaign, l: Lane, today: string, call = today): number {
  const days = daysLeft(c, today);
  if (l.work === "Community" || l.mustKeep || !days) return 0;
  return (l.moneyOpen * Math.max(0, daysBetween(addWorkdays(call, c.approvalDays), c.release))) / days;
}

const keyOf = (open: string[], stop: string[]) => (open.length || stop.length ? `${open.join(",")}/${stop.join(",")}` : "hold");

/** What happens to one campaign if these lanes get money and these unpaid lanes stop, decided on `call`. */
export function evaluate(c: Campaign, rules: Rules, today: string, open: string[], stop: string[], call = today): Option {
  const base = forecast(c, today);
  const days = daysLeft(c, today);
  const stopped = c.lanes.filter((l) => stop.includes(l.id) && l.work === "Community" && !l.mustKeep);
  const loss = stopped.reduce((sum, l) => sum + laneForecast(c, l, today), 0);
  let need = c.target - (base - loss);

  const sinks = c.lanes.filter((l) => open.includes(l.id) && proven(l))
    .map((lane) => ({ lane, cost: costPer(c, lane), room: room(c, lane, rules, today, call) }))
    .sort((a, b) => a.cost - b.cost);
  const sources = c.lanes.flatMap((lane) => {
    const total = movable(c, lane, today, call);
    const idle = Math.min(total, planned(lane) - spendable(lane, days));
    return [{ lane, cost: Infinity, left: idle }, { lane, cost: costPer(c, lane), left: total - idle }];
  }).filter((s) => s.left > 0).sort((a, b) => b.cost - a.cost);

  const moves: Move[] = [];
  for (const source of sources) {
    for (const sink of sinks) {
      if (sink.lane === source.lane || need <= EPS || sink.cost > (1 - rules.minSaving) * source.cost + EPS) continue;
      const perDollar = 1 / sink.cost - 1 / source.cost;
      const limit = Math.floor((Math.min(source.left, sink.room) + EPS) / STEP) * STEP;
      const amount = Math.min(limit, Math.ceil((need / perDollar - EPS) / STEP) * STEP);
      if (amount <= 0) continue;
      const gain = amount * perDollar;
      source.left -= amount;
      sink.room -= amount;
      need -= gain;
      const same = moves.find((m) => m.from === source.lane.id && m.to === sink.lane.id);
      if (same) { same.amount += amount; same.gain += gain; }
      else moves.push({ from: source.lane.id, to: sink.lane.id, amount, gain });
    }
  }

  const fed = open.filter((id) => moves.some((m) => m.to === id));
  const stopIds = stopped.map((l) => l.id);
  const after = base - loss + moves.reduce((sum, m) => sum + m.gain, 0);
  const setupHours = c.lanes.filter((l) => fed.includes(l.id))
    .reduce((sum, l) => sum + (l.work === "Community" ? 0 : rules.work[l.work].hours), 0);
  const freedHours = stopped.reduce((sum, l) => sum + l.weeklyHours, 0);
  const reached = (n: number) => Math.min(c.target, n);
  const value = (c.annualFee * (reached(after) - reached(base))) / c.target;
  // Decided a week later, the same lanes close less, or nothing: that difference is what makes a choice urgent.
  const later = call === today && fed.length ? evaluate(c, rules, today, fed, stopIds, addDays(today, 7)).value : value;
  const urgent = Math.min(value, Math.max(0, value - later));
  return {
    key: keyOf(fed, stopIds), open: fed, stop: stopIds, moves, setupHours, freedHours, forecast: base, after, value, urgent,
    // The dollar per freed hour only breaks ties: work that harms nothing is still not stopped without a use for the hours.
    score: urgent + rules.laterWeight * (value - urgent) - rules.hourFloor * setupHours - freedHours,
  };
}

export const hold = (c: Campaign, today: string) => evaluate(c, { minLiveDays: 0, laterWeight: 0, hourFloor: 0 } as Rules, today, [], []);

const subsets = (ids: string[]) =>
  Array.from({ length: 2 ** ids.length }, (_, bits) => ids.filter((_, i) => bits & (1 << i)));

/** Every distinct choice that leaves the campaign no further from its target than doing nothing. */
export function options(c: Campaign, rules: Rules, today: string): Option[] {
  const sinks = c.lanes.filter((l) => proven(l) && room(c, l, rules, today) >= STEP).map((l) => l.id);
  const stops = c.lanes.filter((l) => l.work === "Community" && !l.mustKeep && l.weeklyHours > 0 && daysLeft(c, today) > 0).map((l) => l.id);
  const found = new Map<string, Option>();
  for (const stop of subsets(stops)) {
    for (const open of subsets(sinks)) {
      const o = evaluate(c, rules, today, open, stop);
      if (Math.min(c.target, o.after) >= Math.min(c.target, o.forecast) - EPS && !found.has(o.key)) found.set(o.key, o);
    }
  }
  return [...found.values()];
}

/** The most fee gap this campaign could close, hours aside, if the call were made `delay` days from today. */
export const bestValue = (c: Campaign, rules: Rules, today: string, delay: number) =>
  evaluate(c, rules, today, c.lanes.map((l) => l.id), [], addDays(today, delay)).value;

export const waitCost = (c: Campaign, rules: Rules, today: string) =>
  Math.max(0, bestValue(c, rules, today, 0) - bestValue(c, rules, today, 7));

interface State { hours: number; score: number; last?: [string, Option]; before: State[] }

/** Keep only states that no other state beats on both hours and score. */
function frontier(states: State[]): State[] {
  states.sort((a, b) => a.hours - b.hours || b.score - a.score);
  let best = -Infinity;
  return states.filter((s) => s.score > best + EPS && ((best = s.score), true));
}

export function optimise({ campaigns, teams, rules, callDate }: Portfolio, pins: Record<string, string> = {}): Plan {
  const brokenPins: string[] = [];
  const names = [...new Set([...teams.map((t) => t.name), ...campaigns.map((c) => c.team)])];
  const freeOf = (name: string) => teams.find((t) => t.name === name)?.freeHours ?? 0;
  const keep = 1 - rules.handoverLoss;

  // `hours` here is what a team is short; a spare hour lent elsewhere is worth less than an hour.
  let all: State[] = [{ hours: 0, score: 0, before: [] }];
  for (const name of names) {
    let team: State[] = [{ hours: 0, score: 0, before: [] }];
    for (const c of campaigns.filter((x) => x.team === name)) {
      let choices = options(c, rules, callDate);
      if (pins[c.id]) {
        const fixed = choices.filter((o) => o.key === pins[c.id]);
        if (fixed.length) choices = fixed;
        else brokenPins.push(c.id);
      }
      const own = frontier(choices.map((o): State => ({ hours: o.setupHours - o.freedHours, score: o.score, last: [c.id, o], before: [] })));
      team = frontier(team.flatMap((s) => own.map((o): State => ({
        hours: s.hours + o.hours, score: s.score + o.score, last: o.last, before: [s],
      }))));
    }
    all = frontier(all.flatMap((s) => team.map((t): State => {
      const left = freeOf(name) - t.hours;
      return { hours: s.hours - (left > 0 ? left * keep : left), score: s.score + t.score, before: [s, t] };
    })));
  }

  const fits = all.filter((s) => s.hours <= EPS);
  const pick = fits.length ? fits.reduce((a, b) => (b.score > a.score ? b : a)) : all[0];
  const choices: Record<string, Option> = {};
  const collect = (s: State) => { if (s.last) choices[s.last[0]] = s.last[1]; s.before.forEach(collect); };
  collect(pick);

  const sheet = names.map((name): TeamHours => {
    const mine = campaigns.filter((c) => c.team === name).map((c) => choices[c.id]);
    return {
      name, free: freeOf(name), lends: 0, borrows: 0, short: 0,
      setup: mine.reduce((s, o) => s + o.setupHours, 0), freed: mine.reduce((s, o) => s + o.freedHours, 0),
    };
  });
  for (const t of sheet) {
    let need = t.setup - t.freed - t.free;
    for (const other of sheet) {
      if (need <= EPS) break;
      const spare = other.free + other.freed - other.setup - other.lends;
      const lent = Math.min(spare, need / keep);
      if (lent <= EPS) continue;
      other.lends += lent;
      t.borrows += lent * keep;
      need -= lent * keep;
    }
    t.short = need > EPS ? need : 0;
  }
  return {
    choices, teams: sheet, brokenPins, shortBy: fits.length ? 0 : pick.hours,
    value: Object.values(choices).reduce((s, o) => s + o.value, 0),
  };
}

export type LaneCode =
  | "opened" | "source" | "stopped" | "unpaid" | "met" | "late" | "unproven" | "full" | "dear" | "worth" | "unneeded" | "hours";

/** Why a lane is, or is not, part of the chosen plan. */
export function explainLane(c: Campaign, id: string, rules: Rules, today: string, chosen: Option) {
  const lane = c.lanes.find((l) => l.id === id)!;
  const window = laneWindow(c, lane, rules, today);
  const into = chosen.moves.filter((m) => m.to === id).reduce((s, m) => s + m.amount, 0);
  const out = chosen.moves.filter((m) => m.from === id).reduce((s, m) => s + m.amount, 0);
  const alone = evaluate(c, rules, today, [id], []);
  const code = ((): LaneCode => {
    if (into) return "opened";
    if (out) return "source";
    if (chosen.stop.includes(id)) return "stopped";
    if (lane.work === "Community") return "unpaid";
    if (chosen.forecast >= c.target) return "met";
    if (window.liveDays < rules.minLiveDays) return "late";
    if (!proven(lane)) return "unproven";
    if (room(c, lane, rules, today) < STEP) return "full";
    if (!alone.moves.length) return "dear";
    if (alone.score <= 0) return "worth";
    const extra = evaluate(c, rules, today, [...chosen.open, id], chosen.stop);
    return extra.score > chosen.score + EPS ? "hours" : "unneeded";
  })();
  return { code, into, out, alone, ...window };
}
