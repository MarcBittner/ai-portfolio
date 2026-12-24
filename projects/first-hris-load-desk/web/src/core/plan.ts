import type { Answers } from "./answers";
import { ROLE_NAME, WORKS_HERE } from "./policy";
import type { Data, DivisionPlan, Hold, Plan, Policy, Role, Roster } from "./types";

type Cost = Record<Role, number>;
export interface Need {
  id: string;
  size: number;
  holdLimit: number;
  partner: number;
  /** Cost of questions nobody can be held out of. */
  fixed: Cost;
  units: { person: string; cost: Cost }[];
  /** Questions this division shares with another one. */
  shared: string[];
}
interface Pick { id: string; hold: string[] }
interface State { people: number; payroll: number; minutes: number; loads: number; picks: Pick[] }
export interface Solution extends State { exact: boolean }

const MAX_SHARED = 8, MAX_SHARED_LARGE = 2;
/** Beyond this size every combination would freeze the page, so fewer are carried along and the plan says it may not be the best. */
const LARGE_QUESTIONS = 40, LARGE_DIVISIONS = 12;
const WIDTH = { full: 1500, large: 40 };
/** Keeps an even spread, from the plans that load most to the ones that cost least. */
const thin = <T,>(list: T[], width: number) => Array.from({ length: width }, (_, i) => list[Math.floor((i * list.length) / width)]);
const better = (a: State, b: State) => a.loads - b.loads || b.minutes - a.minutes;

/** Keeps the states no other state beats on every count. */
function front<T extends { people: number; payroll: number; minutes: number; loads: number }>(states: T[], width: number, cut: () => void): T[] {
  states.sort((a, b) => b.loads - a.loads || a.minutes - b.minutes || a.payroll - b.payroll || a.people - b.people);
  const kept: T[] = [];
  for (const s of states) if (!kept.some((k) => k.people <= s.people && k.payroll <= s.payroll && k.minutes <= s.minutes)) kept.push(s);
  if (kept.length <= width) return kept;
  cut();
  return thin(kept, width);
}

/** Ways to finish one division: each unsettled person is either asked about or held out of this load. */
function ways(n: Need, cap: { people: number; payroll: number }, holdMinutes: number, width: number, cut: () => void): State[] {
  type W = State & { partner: number; held: string[] };
  let list: W[] = [{ people: n.fixed.people, payroll: n.fixed.payroll, partner: n.fixed.partner, minutes: n.fixed.people + n.fixed.payroll + n.fixed.partner, loads: n.size, picks: [], held: [] }];
  const fits = (w: W) => w.people <= cap.people && w.payroll <= cap.payroll && w.partner <= n.partner && w.held.length <= n.holdLimit;
  list = list.filter(fits);
  for (const u of n.units) {
    const next = list.flatMap((w): W[] => [
      { ...w, people: w.people + u.cost.people, payroll: w.payroll + u.cost.payroll, partner: w.partner + u.cost.partner, minutes: w.minutes + u.cost.people + u.cost.payroll + u.cost.partner },
      { ...w, payroll: w.payroll + holdMinutes, minutes: w.minutes + holdMinutes, loads: w.loads - 1, held: [...w.held, u.person] },
    ]).filter(fits);
    next.sort((a, b) => a.held.length - b.held.length || a.minutes - b.minutes);
    list = [];
    for (const w of next) if (!list.some((k) => k.people <= w.people && k.payroll <= w.payroll && k.partner <= w.partner && k.held.length <= w.held.length && k.minutes <= w.minutes)) list.push(w);
    if (list.length > width) { cut(); list = thin(list, width); }
  }
  return front(list.map((w) => ({ ...w, picks: [{ id: n.id, hold: w.held }] })), width, cut);
}

const isLarge = (needs: Need[]) => needs.length > LARGE_DIVISIONS || needs.reduce((s, n) => s + n.units.length, 0) > LARGE_QUESTIONS;

/** The set of divisions that loads the most people in the minutes left, and among those the one that takes the least work. */
export function solve(needs: Need[], cap: { people: number; payroll: number }, shared: Map<string, number>, holdMinutes: number, must: string[] = []): Solution {
  let exact = true;
  const width = isLarge(needs) ? WIDTH.large : WIDTH.full;
  const cut = () => { exact = false; };
  let keys = [...shared.keys()];
  if (keys.length > (width === WIDTH.large ? MAX_SHARED_LARGE : MAX_SHARED)) {
    // Too many to try each way, so every waiting division is charged in full. The plan stays possible but may not be the best.
    cut();
    needs = needs.map((n) => ({ ...n, shared: [], fixed: { ...n.fixed, people: n.fixed.people + n.shared.reduce((s, k) => s + shared.get(k)!, 0) } }));
    keys = [];
  }
  const list = needs.map((n) => ({ n, ways: ways(n, cap, holdMinutes, width, cut) }));
  let best: State | undefined;
  for (let mask = 0; mask < 1 << keys.length; mask++) {
    const asked = new Set(keys.filter((_, i) => mask & (1 << i)));
    const cost = [...asked].reduce((s, k) => s + shared.get(k)!, 0);
    if (cost > cap.people) continue;
    let states: State[] = [{ people: cost, payroll: 0, minutes: cost, loads: 0, picks: [] }];
    for (const { n, ways: w } of list) {
      const can = n.shared.every((k) => asked.has(k)) ? w : [];
      const next = must.includes(n.id) ? [] : [...states];
      for (const s of states) for (const o of can) {
        const people = s.people + o.people, payroll = s.payroll + o.payroll;
        if (people <= cap.people && payroll <= cap.payroll) next.push({ people, payroll, minutes: s.minutes + o.minutes, loads: s.loads + o.loads, picks: [...s.picks, ...o.picks] });
      }
      states = front(next, width, cut);
      if (!states.length) break;
    }
    if (states[0] && (!best || better(states[0], best) > 0)) best = states[0];
  }
  return { ...(best ?? { people: 0, payroll: 0, minutes: 0, loads: -1, picks: [] }), exact };
}

const LOOK_AHEAD = 480;

export function makePlan(data: Data, roster: Roster, policy: Policy, answers: Answers, holds: Record<string, Hold>): Plan {
  const spent = { people: 0, payroll: 0 };
  const partnerSpent: Record<string, number> = {};
  for (const a of Object.values(answers)) {
    if (a.role === "partner") partnerSpent[a.division] = (partnerSpent[a.division] ?? 0) + a.spent;
    else spent[a.role] += a.spent;
  }
  for (const h of Object.values(holds)) spent.payroll += h.minutes;
  const cap = { people: Math.max(0, policy.peopleMinutes - spent.people), payroll: Math.max(0, policy.payrollMinutes - spent.payroll) };
  const partnerLeft = Object.fromEntries(data.divisions.map((d) => [d.id, Math.max(0, (policy.partnerMinutes[d.id] ?? d.minutes) - (partnerSpent[d.id] ?? 0))]));

  const shared = new Map<string, number>();
  const loose = roster.questions.filter((q) => !q.divisions.length);
  const all = data.divisions.map((d) => {
    const members = roster.people.filter((p) => p.division === d.id && p.state !== "out");
    const held = members.filter((p) => p.held).length;
    const limit = Math.floor((members.length * policy.holdPercent) / 100);
    const mine = roster.questions.filter((q) => q.divisions.includes(d.id));
    const need: Need = { id: d.id, size: members.length - held, holdLimit: Math.max(0, limit - held), partner: partnerLeft[d.id], fixed: { people: 0, payroll: 0, partner: 0 }, units: [], shared: [] };
    const units = new Map<string, Cost>();
    for (const q of mine) {
      if (q.kind === "SAME") {
        if (q.divisions.length > 1) { shared.set(q.key, q.minutes); need.shared.push(q.key); } else need.fixed[q.role] += q.minutes;
        continue;
      }
      if (WORKS_HERE.has(q.kind)) { need.fixed[q.role] += q.minutes; continue; }
      const c = units.get(q.people[0]) ?? { people: 0, payroll: 0, partner: 0 };
      c[q.role] += q.minutes;
      units.set(q.people[0], c);
    }
    need.units = [...units].map(([person, cost]) => ({ person, cost }));
    return { d, members, held, limit, mine, need };
  });
  const alive = all.filter((x) => x.members.length && x.held <= x.limit);
  const needs = alive.map((x) => x.need);
  const run = (c = cap, must: string[] = []) => solve(needs, c, shared, policy.holdMinutes, must);
  const best = run();
  const inPlan = new Map(best.picks.map((p) => [p.id, p]));

  const divisions = all.map(({ d, members, held, limit, mine, need }): DivisionPlan => {
    const cost: Cost = { people: 0, payroll: 0, partner: 0 };
    for (const q of mine) cost[q.role] += q.minutes;
    const got = inPlan.get(d.id);
    const base = { id: d.id, size: members.length, held, holdLimit: limit, open: mine.length, minutes: cost, answer: [] as string[], hold: [] as string[], loads: 0 };
    if (!members.length) return { ...base, verdict: "next", reason: "Nobody is in this division yet." };
    if (held > limit) return { ...base, verdict: "next", reason: `${held} held out, and the limit is ${limit} of ${members.length}. Put someone back into the load.` };
    if (!mine.length) return { ...base, verdict: "ready", loads: need.size, reason: held ? `Nothing left to ask. ${held} paid by hand this run.` : "Nothing left to ask." };
    if (got) {
      const answer = mine.filter((q) => q.kind === "SAME" || WORKS_HERE.has(q.kind) || !got.hold.includes(q.people[0])).map((q) => q.key);
      return { ...base, verdict: "can", loads: need.size - got.hold.length, answer, hold: got.hold, reason: "" };
    }
    return { ...base, verdict: "next", reason: whyNot(d.id, cost) };
  });

  function whyNot(id: string, cost: Cost): string {
    const partnerOnly = solve([needs.find((n) => n.id === id)!], { people: 1e6, payroll: 1e6 }, shared, policy.holdMinutes);
    if (partnerOnly.loads <= 0) return `Its ops partner has ${partnerLeft[id]} minutes left and its questions need ${cost.partner}.`;
    if (isLarge(needs)) return `Its questions need ${cost.payroll} payroll and ${cost.people} people minutes. Other divisions bring in more people for the time.`;
    const keep = [...inPlan.keys(), id];
    const more: string[] = [];
    for (const role of ["payroll", "people"] as const) {
      const fits = (extra: number) => run({ ...cap, [role]: cap[role] + extra }, keep).loads >= 0;
      if (!fits(LOOK_AHEAD)) continue;
      let lo = 0, hi = LOOK_AHEAD;
      while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (fits(mid)) hi = mid; else lo = mid; }
      more.push(`${hi} more ${role} minutes`);
    }
    const forced = run(cap, [id]);
    const lost = forced.loads >= 0 ? [...inPlan.keys()].filter((k) => !forced.picks.some((p) => p.id === k)) : [];
    const swap = lost.length ? ` Taking it now would push out ${lost.join(" and ")} and load ${best.loads - forced.loads} fewer ${best.loads - forced.loads === 1 ? "person" : "people"}.` : "";
    if (more.length) return `With ${more.join(", or ")} it goes in too.${swap}`;
    return `${ROLE_NAME.payroll} and ${ROLE_NAME.people.toLowerCase()} are both short of time for it.${swap}`;
  }

  if (loose.length) for (const d of divisions) if (d.verdict === "ready") d.reason += ` ${loose.length} ${loose.length === 1 ? "person has" : "people have"} no division yet and may belong here.`;
  const loads = divisions.reduce((s, d) => s + d.loads, 0);
  return {
    divisions, loads, loadsNow: divisions.reduce((s, d) => s + (d.verdict === "ready" ? d.loads : 0), 0), total: roster.people.filter((p) => p.state !== "out").length,
    left: { ...cap, partner: partnerLeft }, use: spent, exact: best.exact,
  };
}
