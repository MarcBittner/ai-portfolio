import { cellsOf, cumulative, monthsOf } from "./plan.js";

/**
 * @typedef {import("./plan.js").Plan} Plan
 * @typedef {import("./plan.js").Node} Node
 * @typedef {{office: string, quarter: number}} QuarterLine
 * @typedef {{line: number, amount: number}} Holder
 *
 * @typedef {object} Spread
 * @property {true} ok
 * @property {Float64Array} values
 * @property {number} before
 * @property {number} target
 * @property {number} changed cells with a new amount
 * @property {number} heldCells cells stopped by obligated or committed money
 * @property {number} movedByHeld dollars other cells took on because of them
 * @property {number} against cells that moved the other way so a quarter line holds
 * @property {QuarterLine[]} tight quarter lines that shaped the result
 * @property {boolean} stillOver an office remains over an allotment it was already over
 *
 * @typedef {object} Refusal
 * @property {false} ok
 * @property {"floor" | "ceiling" | "nothing-open"} code
 * @property {number} before
 * @property {number} reachable
 * @property {Holder[]} holders
 */

/**
 * Put `target` on a row and period. Open cells keep their proportions, except that no cell goes below
 * its held money and no office passes its cumulative allotment at any quarter end.
 * @param {Plan} plan @param {ArrayLike<number>} current @param {Uint8Array} locks
 * @param {Node} node @param {string} period @param {number} target
 * @returns {Spread | Refusal}
 */
export function spread(plan, current, locks, node, period, target) {
  const selected = cellsOf(node, period);
  const open = selected.filter((c) => c % 12 >= plan.closed && !locks[c]);
  const before = total(selected, current);
  const fixed = before - total(open, current);
  /** @type {(code: Refusal["code"], reachable: number) => Refusal} */
  const refuse = (code, reachable) => ({ ok: false, code, before, reachable, holders: holders(plan, current, locks, node, period) });
  if (!open.length) return refuse("nothing-open", before);

  const need = target - fixed;
  const lowest = total(open, plan.held);
  if (need < lowest) return refuse("floor", fixed + lowest);

  let limits = quarterLimits(plan, current, open, false);
  if (need > highest(limits, open, plan)) limits = quarterLimits(plan, current, open, true);
  const most = highest(limits, open, plan);
  if (need > most) return refuse("ceiling", fixed + most);

  const values = Float64Array.from(current);
  /** @type {QuarterLine[]} */
  const tight = [];
  allocate(plan, current, open, need, limits, values, tight);

  const free = share(open, need, current, null);
  const result = { changed: 0, heldCells: 0, movedByHeld: 0, against: 0 };
  open.forEach((c, i) => {
    const move = values[c] - current[c];
    if (move) result.changed++;
    if (move * (target - before) < 0) result.against++;
    if (values[c] === plan.held[c] && free[i] < values[c]) {
      result.heldCells++;
      result.movedByHeld += values[c] - free[i];
    }
  });
  const after = cumulative(plan, values);
  const offices = new Set(open.map((c) => plan.lines[Math.floor(c / 12)][0]));
  const stillOver = [...offices].some((o) => plan.allotments[o]?.some((limit, q) => (after.get(o)?.[q] ?? 0) > limit));
  tight.sort((a, b) => a.quarter - b.quarter);
  return { ok: true, values, before, target, ...result, tight, stillOver };
}

/** What a spread that knows nothing about held money, closed months or allotments would do.
 * @param {Plan} plan @param {ArrayLike<number>} current @param {Node} node @param {string} period @param {number} target */
export function proportional(plan, current, node, period, target) {
  const cells = cellsOf(node, period);
  const values = Float64Array.from(current);
  share(cells, Math.max(0, target), current, null).forEach((v, i) => (values[cells[i]] = v));
  return values;
}

/**
 * Room for the open cells of each office, cumulative by quarter. With `asPublished`, an office that is
 * already over its allotment may stay where it is.
 * @param {Plan} plan @param {ArrayLike<number>} current @param {number[]} open @param {boolean} asPublished
 */
function quarterLimits(plan, current, open, asPublished) {
  const now = cumulative(plan, current);
  /** @type {Map<string, number[]>} */
  const limits = new Map();
  for (const [office, cells] of byOffice(plan, open)) {
    const movable = byQuarter(cells, current);
    const floor = byQuarter(cells, plan.held);
    const lifted = byQuarter(cells, cells.reduce((m, c) => m.set(c, Math.max(current[c], plan.held[c])), new Map()));
    const allotment = plan.allotments[office] ?? Array(4).fill(Infinity);
    const totals = /** @type {number[]} */ (now.get(office));
    const room = allotment.map((limit, q) => {
      const elsewhere = totals[q] - movable[q];
      const strict = limit - elsewhere;
      return asPublished || strict < floor[q] ? Math.max(strict, lifted[q]) : strict;
    });
    for (let q = 2; q >= 0; q--) room[q] = Math.min(room[q], room[q + 1]);
    limits.set(office, room);
  }
  return limits;
}

/** @param {Map<string, number[]>} limits @param {number[]} open @param {Plan} plan */
function highest(limits, open, plan) {
  let most = 0;
  for (const office of byOffice(plan, open).keys()) most += /** @type {number[]} */ (limits.get(office))[3];
  return most;
}

/**
 * Nested resource allocation by decomposition: spread as if there were no quarter lines, find the line
 * each office misses by most, fix those quarters to their limit, and solve the two parts on their own.
 * @param {Plan} plan @param {ArrayLike<number>} weights @param {number[]} cells @param {number} need
 * @param {Map<string, number[]>} limits @param {Float64Array} out @param {QuarterLine[]} tight
 */
function allocate(plan, weights, cells, need, limits, out, tight) {
  if (!cells.length) return;
  share(cells, need, weights, plan.held).forEach((v, i) => (out[cells[i]] = v));
  /** @type {number[]} */
  const early = [];
  /** @type {number[]} */
  const late = [];
  const lateLimits = new Map(limits);
  let earlyNeed = 0;
  for (const [office, own] of byOffice(plan, cells)) {
    const limit = /** @type {number[]} */ (limits.get(office));
    const over = byQuarter(own, out).map((t, q) => t - limit[q]);
    const worst = Math.max(...over);
    if (worst <= 0) {
      late.push(...own);
      continue;
    }
    const quarter = over.indexOf(worst);
    if (!tight.some((t) => t.office === office && t.quarter === quarter)) tight.push({ office, quarter });
    earlyNeed += limit[quarter];
    for (const c of own) (quarterOf(c) <= quarter ? early : late).push(c);
    lateLimits.set(office, limit.map((l, q) => (q <= quarter ? Infinity : l - limit[quarter])));
  }
  if (!early.length) return;
  allocate(plan, weights, early, earlyNeed, limits, out, tight);
  allocate(plan, weights, late, need - earlyNeed, lateLimits, out, tight);
}

/**
 * Whole dollars in proportion to `weights`, never below `floors`, adding up to `need` exactly.
 * @param {number[]} cells @param {number} need @param {ArrayLike<number>} weights @param {ArrayLike<number> | null} floors
 */
function share(cells, need, weights, floors) {
  const flat = cells.every((c) => weights[c] === 0);
  const weight = cells.map((c) => (flat ? 1 : weights[c]));
  const out = new Array(cells.length).fill(0);
  let open = cells.map((_, i) => i);
  let left = need;
  for (let again = floors !== null; again; ) {
    again = false;
    const rate = left / open.reduce((t, i) => t + weight[i], 0);
    /** @type {number[]} */
    const stay = [];
    let taken = 0;
    for (const i of open) {
      const floor = /** @type {ArrayLike<number>} */ (floors)[cells[i]];
      if (floor > 0 && weight[i] * rate < floor) {
        out[i] = floor;
        taken += floor;
        again = true;
      } else stay.push(i);
    }
    left -= taken;
    open = stay;
    if (!open.length) break;
  }
  if (!open.length) return out;
  let whole = open.reduce((t, i) => t + weight[i], 0);
  if (whole === 0) {
    for (const i of open) weight[i] = 1;
    whole = open.length;
  }
  const rate = left / whole;
  const parts = open.map((i) => {
    const exact = weight[i] * rate;
    out[i] = Math.floor(exact);
    left -= out[i];
    return { i, rest: exact - out[i] };
  });
  parts.sort((a, b) => b.rest - a.rest || a.i - b.i);
  for (let k = 0; left > 0; k = (k + 1) % parts.length, left--) out[parts[k].i]++;
  return out;
}

/** The lines that keep a total from going lower, largest first.
 * @param {Plan} plan @param {ArrayLike<number>} current @param {Uint8Array} locks @param {Node} node @param {string} period */
function holders(plan, current, locks, node, period) {
  const months = monthsOf(period);
  /** @type {Holder[]} */
  const list = [];
  for (let line = node.from; line < node.to; line++) {
    let amount = 0;
    for (const m of months) {
      const c = line * 12 + m;
      amount += m < plan.closed || locks[c] ? current[c] : plan.held[c];
    }
    if (amount > 0) list.push({ line, amount });
  }
  return list.sort((a, b) => b.amount - a.amount).slice(0, 3);
}

/** @param {number} cell */
const quarterOf = (cell) => Math.floor((cell % 12) / 3);

/** @param {number[]} cells @param {ArrayLike<number>} values */
const total = (cells, values) => cells.reduce((t, c) => t + values[c], 0);

/** @param {number[]} cells @param {ArrayLike<number> | Map<number, number>} values cumulative by quarter */
function byQuarter(cells, values) {
  const out = [0, 0, 0, 0];
  for (const c of cells) out[quarterOf(c)] += values instanceof Map ? (values.get(c) ?? 0) : values[c];
  for (let q = 1; q < 4; q++) out[q] += out[q - 1];
  return out;
}

/** @param {Plan} plan @param {number[]} cells */
function byOffice(plan, cells) {
  /** @type {Map<string, number[]>} */
  const groups = new Map();
  for (const c of cells) {
    const office = plan.lines[Math.floor(c / 12)][0];
    const group = groups.get(office);
    if (group) group.push(c);
    else groups.set(office, [c]);
  }
  return groups;
}
