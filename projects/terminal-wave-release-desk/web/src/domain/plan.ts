export const HORIZON = 8;
export const MAX_WAVES = 10;
const NODE_LIMIT = 100_000;

export interface Wave {
  id: string;
  unit: string;
  needs: Record<string, number>;
  merchants: number;
  confirmed: number;
  certifiedWeek: number;
  promisedWeek: number;
  closedWeeks: number[];
  delayCost: number;
  missCost: number;
}
export interface PlanInput {
  waves: Wave[];
  supply: Record<string, number[]>;
  models: Record<string, { swapsPerWeek: number; reserve: number }>;
  stagingPerWeek: number;
  confirmShare: number;
  confirmPace: number;
}
export type Weeks = Record<string, number | null>;
export interface Plan { weeks: Weeks; cost: number; exact: boolean }
export interface PinnedPlan extends Plan { pins: Record<string, number>; broken: string[] }

const sum = (xs: number[]) => xs.reduce((a, b) => a + b, 0);
export const unitsOf = (w: Wave): number => sum(Object.values(w.needs));

/** Smallest stock that covers all swaps in a resupply period in `cover` of the cases, swaps being Poisson. */
export function reserveFor(swapsPerWeek: number, resupplyWeeks: number, cover: number): number {
  const mean = swapsPerWeek * resupplyWeeks;
  if (mean <= 0) return 0;
  // Weights relative to the peak, because e^-mean is zero in floating point for a large estate.
  const peak = Math.floor(mean), reach = Math.ceil(12 * Math.sqrt(mean) + 30);
  const low = Math.max(0, peak - reach);
  const w: number[] = [];
  w[peak - low] = 1;
  for (let k = peak; k > low; k--) w[k - 1 - low] = (w[k - low] * k) / mean;
  for (let k = peak; k < peak + reach; k++) w[k + 1 - low] = (w[k - low] * mean) / (k + 1);
  const total = sum(w);
  let acc = 0;
  for (let i = 0; i < w.length; i++) {
    acc += w[i];
    if (acc / total >= cover) return low + i;
  }
  return peak + reach;
}

export function confirmedFrom(w: Wave, share: number, pace: number): number {
  const short = Math.ceil(w.merchants * share - 1e-9) - w.confirmed;
  if (short <= 0) return 1;
  return pace > 0 ? 1 + Math.ceil(short / pace) : Infinity;
}

export const waveCost = (w: Wave, week: number | null): number =>
  week === null ? w.missCost + (HORIZON + 1 - w.promisedWeek) * w.delayCost : Math.max(0, week - w.promisedWeek) * w.delayCost;

export const stagingFree = (input: PlanInput): number =>
  input.stagingPerWeek - Math.ceil(sum(Object.values(input.models).map((m) => m.swapsPerWeek)));

/** Units free for waves up to each week: arrivals, less swaps already sent, less the reserve. */
export function freeStock(input: PlanInput, model: string): number[] {
  const m = input.models[model] ?? { swapsPerWeek: 0, reserve: 0 };
  let have = 0;
  return Array.from({ length: HORIZON + 1 }, (_, w) => {
    have += input.supply[model]?.[w] ?? 0;
    return w === 0 ? 0 : Math.floor(have - m.swapsPerWeek * (w - 1) + 1e-9) - m.reserve;
  });
}

function closedReason(input: PlanInput, w: Wave, week: number): Reason[] {
  const out: Reason[] = [];
  if (w.closedWeeks.includes(week)) out.push({ kind: "closed", text: "The business unit is in its busy season and takes no change this week." });
  if (week < w.certifiedWeek) out.push({ kind: "certified", text: `The software is certified from week ${w.certifiedWeek}.` });
  const from = confirmedFrom(w, input.confirmShare, input.confirmPace);
  if (week < from) {
    const need = Math.ceil(w.merchants * input.confirmShare - 1e-9);
    out.push({
      kind: "confirmed",
      text: `${w.confirmed} of ${w.merchants} merchants have confirmed address and contact, ${need} are needed. ` +
        (from === Infinity ? "Nobody is confirming more." : `At ${input.confirmPace} a week that is week ${from}.`),
    });
  }
  if (unitsOf(w) > stagingFree(input)) {
    out.push({ kind: "staging", text: `${unitsOf(w)} terminals are more than the ${Math.max(0, stagingFree(input))} the warehouse can stage in a week. Split the wave.` });
  }
  return out;
}

/** The cheapest plan that keeps every rule, or null when the pins cannot all be kept. */
export function solve(input: PlanInput, pins: Record<string, number> = {}): Plan | null {
  const models = [...new Set(input.waves.flatMap((w) => Object.keys(w.needs)))];
  const free = models.map((m) => freeStock(input, m));
  const staging = stagingFree(input);
  // Cost first, then the earliest total week: weeks of ten waves stay below 1,000.
  const score = (w: Wave, week: number | null) => waveCost(w, week) * 1000 + (week ?? HORIZON + 1);

  const items = input.waves.map((w) => {
    const pin = Object.hasOwn(pins, w.id) ? pins[w.id] : undefined;
    const weeks: (number | null)[] = [];
    for (let k = 1; k <= HORIZON; k++) if ((pin === undefined || pin === k) && !closedReason(input, w, k).length) weeks.push(k);
    if (pin === undefined) weeks.push(null);
    weeks.sort((a, b) => score(w, a) - score(w, b));
    return { w, weeks, units: unitsOf(w), needs: models.map((m) => w.needs[m] ?? 0) };
  });
  if (items.some((i) => !i.weeks.length)) return null;
  items.sort((a, b) => b.w.delayCost - a.w.delayCost || b.units - a.units);

  const sent = models.map(() => Array<number>(HORIZON + 1).fill(0));
  const staged = Array<number>(HORIZON + 1).fill(0);
  const now: (number | null)[] = [];
  let best = Infinity, bestWeeks: (number | null)[] | null = null, nodes = 0;

  /** Per model, the most a wave may still take in each week without breaking that week or a later one in use. */
  const room = () => models.map((_, m) => {
    let gone = sent[m].reduce((a, b) => a + b, 0), later = Infinity;
    const out = Array<number>(HORIZON + 1).fill(0);
    for (let k = HORIZON; k >= 1; k--) {
      out[k] = Math.min(later, free[m][k] - gone);
      if (sent[m][k] > 0) later = out[k];
      gone -= sent[m][k];
    }
    return out;
  });
  const place = (i: number, score0: number) => {
    if (i === items.length) { if (score0 < best) { best = score0; bestWeeks = [...now]; } return; }
    if (++nodes > NODE_LIMIT) return;
    const left = room();
    const fits = (it: (typeof items)[number], week: number | null) =>
      week === null || (staged[week] + it.units <= staging && it.needs.every((n, m) => !n || n <= left[m][week]));
    // The waves still to place cannot cost less than each would on its own in the room that is left.
    let rest = 0;
    for (let j = i + 1; j < items.length; j++) {
      const week = items[j].weeks.find((k) => fits(items[j], k));
      if (week === undefined) return;
      rest += score(items[j].w, week);
    }
    const it = items[i];
    for (const week of it.weeks) {
      const next = score0 + score(it.w, week);
      if (next + rest >= best) break;
      if (!fits(it, week)) continue;
      now[i] = week;
      if (week === null) { place(i + 1, next); continue; }
      staged[week] += it.units;
      it.needs.forEach((n, m) => { sent[m][week] += n; });
      place(i + 1, next);
      staged[week] -= it.units;
      it.needs.forEach((n, m) => { sent[m][week] -= n; });
    }
  };
  place(0, 0);
  if (!bestWeeks) return null;
  const found: (number | null)[] = bestWeeks;
  const weeks: Weeks = Object.fromEntries(input.waves.map((w) => [w.id, found[items.findIndex((i) => i.w === w)]]));
  return { weeks, cost: sum(input.waves.map((w) => waveCost(w, weeks[w.id]))), exact: nodes <= NODE_LIMIT };
}

/** Keeps the promises that can be kept, in the order they were made, and names the ones that cannot. */
export function planWithPins(input: PlanInput, pins: Record<string, number>): PinnedPlan {
  const kept: Record<string, number> = {};
  const broken: string[] = [];
  let plan = solve(input)!;
  for (const [id, week] of Object.entries(pins)) {
    if (!input.waves.some((w) => w.id === id)) continue;
    const next = solve(input, { ...kept, [id]: week });
    if (next) { kept[id] = week; plan = next; } else broken.push(id);
  }
  return { ...plan, pins: kept, broken };
}

export interface Reason { kind: "closed" | "certified" | "confirmed" | "staging" | "stock"; text: string; model?: string; short?: number }
export interface CellInfo {
  chosen: boolean;
  reasons: Reason[];
  whatIf: { extraCost: number; moved: { id: string; from: number | null; to: number | null }[] } | null;
  /** Locks on other waves that alone make this week impossible. */
  locks: string[];
}

export function reasonsAgainst(input: PlanInput, weeks: Weeks, id: string, week: number): Reason[] {
  const wave = input.waves.find((w) => w.id === id)!;
  const reasons = closedReason(input, wave, week);
  const others = input.waves.filter((w) => w.id !== id && weeks[w.id] !== null);
  const same = others.filter((w) => weeks[w.id] === week);
  const staged = sum(same.map(unitsOf));
  if (unitsOf(wave) <= stagingFree(input) && staged + unitsOf(wave) > stagingFree(input)) {
    reasons.push({ kind: "staging", text: `The warehouse can stage ${stagingFree(input)} wave terminals in a week and ${staged} are taken by ${same.map((w) => w.id).join(", ")}.` });
  }
  for (const [model, need] of Object.entries(wave.needs)) {
    const free = freeStock(input, model);
    const users = others.filter((w) => w.needs[model]);
    for (let k = week; k <= HORIZON; k++) {
      if (k !== week && !users.some((w) => weeks[w.id] === k)) continue;
      const before = users.filter((w) => weeks[w.id]! <= k);
      const left = free[k] - sum(before.map((w) => w.needs[model]));
      if (left >= need) continue;
      const reserve = input.models[model]?.reserve ?? 0;
      const taken = before.length ? ` ${before.map((w) => `${w.id} takes ${w.needs[model]}`).join(", ")}.` : "";
      reasons.push({
        kind: "stock", model, short: need - Math.max(0, left),
        text: k === week
          ? `${model}: ${need} needed, ${Math.max(0, left)} free after ${reserve} are kept for swaps.${taken}`
          : `${model}: shipping now would leave week ${k} short by ${need - left}.${taken}`,
      });
      break;
    }
  }
  return reasons;
}

export function explainCell(input: PlanInput, plan: PinnedPlan, id: string, week: number): CellInfo {
  const chosen = plan.weeks[id] === week;
  if (chosen) return { chosen, reasons: [], whatIf: null, locks: [] };
  const reasons = reasonsAgainst(input, plan.weeks, id, week);
  const { [id]: _, ...rest } = plan.pins;
  const forced = solve(input, { ...rest, [id]: week });
  return {
    chosen,
    reasons,
    locks: !forced && Object.keys(rest).length && solve(input, { [id]: week }) ? Object.keys(rest) : [],
    whatIf: forced && {
      extraCost: forced.cost - plan.cost,
      moved: input.waves.filter((w) => w.id !== id && forced.weeks[w.id] !== plan.weeks[w.id])
        .map((w) => ({ id: w.id, from: plan.weeks[w.id], to: forced.weeks[w.id] })),
    },
  };
}
