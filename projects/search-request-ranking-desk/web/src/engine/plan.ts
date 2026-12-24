import { checkClaims, type ClaimCheck } from "./claims";
import { changesWording, forecast, isProductPage, KINDS, type Forecast } from "./forecast";
import type { Days, Desk, Team, WorkRequest } from "./types";

export const TEAMS: Team[] = ["dev", "content", "seo"];
export const TEAM_NAMES: Record<Team, string> = { dev: "developer", content: "content", seo: "SEO" };
export const MAX_DAYS = 30, MAX_REQUESTS = 40;

export interface Item { id: string; value: number; days: Days }
export interface Choice { ids: string[]; value: number; fits: boolean }

const halves = (d: number) => Math.ceil(d * 2 - 1e-9);
const room = (d: number) => Math.floor(Math.min(MAX_DAYS, Math.max(0, d)) * 2 + 1e-9);

/** The most valuable set that fits every team's days, found exactly (a knapsack over half days). */
export function choose(items: Item[], capacity: Days, forced: string[]): Choice {
  const must = items.filter((i) => forced.includes(i.id));
  const cap = TEAMS.map((t) => room(capacity[t]) - must.reduce((a, i) => a + halves(i.days[t]), 0));
  const mustValue = must.reduce((a, i) => a + i.value, 0);
  if (cap.some((c) => c < 0)) return { ids: must.map((i) => i.id), value: mustValue, fits: false };
  const free = items.filter((i) => !forced.includes(i.id) && i.value > 0 && TEAMS.every((t, k) => halves(i.days[t]) <= cap[k]));
  const [A, B, C] = cap.map((c) => c + 1), at = (a: number, b: number, c: number) => (a * B + b) * C + c;
  const best = new Float64Array(A * B * C), took = free.map(() => new Uint8Array(A * B * C));
  free.forEach((item, n) => {
    const [x, y, z] = TEAMS.map((t) => halves(item.days[t])), back = at(x, y, z);
    for (let a = A - 1; a >= x; a--) for (let b = B - 1; b >= y; b--) for (let c = C - 1; c >= z; c--) {
      const here = at(a, b, c), withIt = best[here - back] + item.value;
      if (withIt > best[here] + 1e-9) { best[here] = withIt; took[n][here] = 1; }
    }
  });
  const ids = must.map((i) => i.id);
  let here = at(cap[0], cap[1], cap[2]);
  const value = mustValue + best[here];
  for (let n = free.length - 1; n >= 0; n--) if (took[n][here]) {
    ids.push(free[n].id);
    here -= at(halves(free[n].days.dev), halves(free[n].days.content), halves(free[n].days.seo));
  }
  return { ids, value, fits: true };
}

export type Status = "now" | "wait" | "held" | "none";
export interface Member { request: WorkRequest; forecast: Forecast; claims: ClaimCheck | null; days: Days }
export interface Entry extends Item {
  title: string; status: Status; rank: number; members: Member[]; visits: number; pinned: boolean; perShare: number;
}
export interface Plan {
  entries: Entry[]; value: number; visits: number; used: Days; heldValue: number;
  nextDay: Record<Team, number>; pinsDropped: string[];
}

const claimsOf = (r: WorkRequest, d: Desk) => (changesWording(r.kind) ? checkClaims(r.wording, isProductPage(r, d.settings)) : null);

const shareUsed = (days: Days, cap: Days) => TEAMS.reduce((a, t) => a + (days[t] ? (cap[t] > 0 ? days[t] / cap[t] : Infinity) : 0), 0);
const worthOf = (value: number, days: Days, cap: Days) => { const s = shareUsed(days, cap); return s ? value / s : 0; };

function member(r: WorkRequest, d: Desk, taken?: Map<string, string>): Member {
  const claims = claimsOf(r, d);
  const days = { ...r.days, content: r.days.content + (claims?.level === "review" ? 1 : 0) };
  return { request: r, claims, days, forecast: forecast(r, d, taken) };
}

function entry(members: Member[], d: Desk): Entry {
  const [one] = members, days = { dev: 0, content: 0, seo: 0 };
  for (const t of TEAMS) {
    const sum = members.reduce((a, m) => a + m.days[t], 0);
    days[t] = sum ? Math.max(0.5, sum - 0.5 * (members.length - 1)) : 0;
  }
  const value = members.reduce((a, m) => a + m.forecast.value, 0);
  return {
    id: members.map((m) => m.request.id).join("+"), members, days, value, visits: members.reduce((a, m) => a + m.forecast.visits, 0),
    title: members.length > 1 ? `Batch of ${members.length}: ${KINDS[one.request.kind].name.toLowerCase()}, ${one.forecast.shop ? "shop" : "health site"}` : one.request.title,
    status: "wait", rank: 0, pinned: members.some((m) => m.request.pinned), perShare: worthOf(value, days, d.settings.capacity),
  };
}

interface Built { entries: Entry[]; held: Entry[]; choice: Choice; pins: string[]; dropped: string[] }

function build(d: Desk): Built {
  const cap = d.settings.capacity;
  const alone = d.requests.map((r) => member(r, d));
  const held = alone.filter((m) => m.claims?.level === "stop").map((m) => ({ ...entry([m], d), status: "held" as const }));
  const worth = (m: Member) => worthOf(m.forecast.value, m.days, cap);
  const open = alone.filter((m) => m.claims?.level !== "stop").sort((a, b) => Number(b.request.pinned) - Number(a.request.pinned) || worth(b) - worth(a));
  const last: string[] = [];
  for (;;) {
    // The same search on the same page is credited to one request only. If that request ends up
    // waiting, it goes to the back of the queue and the credit passes on.
    const order = [...open.filter((m) => !last.includes(m.request.id)), ...last.map((id) => open.find((m) => m.request.id === id)!)];
    const taken = new Map<string, string>(), holder = new Map<string, string>(), blocked = new Set<string>();
    const members = order.map((m) => {
      const now = member(m.request, d, taken);
      m.forecast.lines.forEach((l) => { if (l.gain > 0) l.keys.forEach((k) => { const h = holder.get(k); if (h) blocked.add(h); }); });
      now.forecast.lines.forEach((l) => { if (l.gain > 0) l.keys.forEach((k) => { taken.set(k, m.request.title); holder.set(k, m.request.id); }); });
      return now;
    });
    const groups = new Map<string, Member[]>();
    for (const m of members) {
      const small = !m.request.pinned && m.forecast.value > 0 && m.forecast.value < d.settings.smallValue;
      const key = small ? [m.request.kind, m.forecast.shop, ...TEAMS.map((t) => m.days[t] > 0)].join() : m.request.id;
      groups.set(key, [...(groups.get(key) ?? []), m]);
    }
    const entries = [...groups.values()].map((g) => entry(g, d));
    const pins: string[] = [], dropped: string[] = [];
    for (const e of entries.filter((x) => x.pinned)) (choose(entries, cap, [...pins, e.id]).fits ? pins : dropped).push(e.id);
    const choice = choose(entries, cap, pins);
    const inNow = new Set(choice.ids.flatMap((id) => id.split("+")));
    const giveUp = order.find((m) => blocked.has(m.request.id) && !inNow.has(m.request.id) && !last.includes(m.request.id));
    if (!giveUp) return { entries, held, choice, pins, dropped };
    last.push(giveUp.request.id);
  }
}

export function buildPlan(d: Desk): Plan {
  const { entries, held, choice, pins, dropped } = build(d), cap = d.settings.capacity;
  for (const e of entries) e.status = choice.ids.includes(e.id) ? "now" : e.value > 0 ? "wait" : "none";
  const order: Status[] = ["now", "wait", "held", "none"];
  const all = [...entries, ...held].sort((a, b) => order.indexOf(a.status) - order.indexOf(b.status) || Number(b.pinned && b.status === "now") - Number(a.pinned && a.status === "now") || b.perShare - a.perShare || b.value - a.value);
  all.forEach((e, i) => { e.rank = i + 1; });
  const now = all.filter((e) => e.status === "now"), used = { dev: 0, content: 0, seo: 0 };
  for (const e of now) for (const t of TEAMS) used[t] += e.days[t];
  const nextDay = Object.fromEntries(TEAMS.map((t) => [t, cap[t] >= MAX_DAYS ? 0 : choose(entries, { ...cap, [t]: cap[t] + 1 }, pins).value - choice.value])) as Record<Team, number>;
  return { entries: all, value: choice.value, visits: now.reduce((a, e) => a + e.visits, 0), used, heldValue: held.reduce((a, e) => a + e.value, 0), nextDay, pinsDropped: dropped };
}

export interface YesCost { lost: number; out: string[]; into: string[]; fits: boolean }

/** What the month loses if an entry must be done, whatever its rank. One answer per entry that is not held. */
export function costsOfYes(d: Desk): Record<string, YesCost> {
  const { entries, pins, choice } = build(d), cap = d.settings.capacity;
  return Object.fromEntries(entries.map((e) => {
    const others = pins.filter((p) => p !== e.id);
    if (choice.ids.includes(e.id) && !pins.includes(e.id)) return [e.id, { lost: 0, out: [], into: [], fits: true }];
    const without = pins.includes(e.id) ? choose(entries, cap, others) : choice, withIt = choose(entries, cap, [...others, e.id]);
    if (!withIt.fits) return [e.id, { lost: 0, out: [], into: [], fits: false }];
    return [e.id, {
      lost: Math.max(0, without.value - withIt.value), fits: true,
      out: without.ids.filter((x) => !withIt.ids.includes(x)), into: withIt.ids.filter((x) => x !== e.id && !without.ids.includes(x)),
    }];
  }));
}
