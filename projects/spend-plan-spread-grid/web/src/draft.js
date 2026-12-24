import { cellsOf, count, money, nodeAt, periodName, sum } from "./plan.js";
import { spread } from "./spread.js";

/**
 * A draft is a list of what the planner asked for, not of the cells that came out. The same list can
 * then be worked out again on a newer plan.
 * @typedef {{id: number, path: string[], period: string}} Target
 * @typedef {Target & {kind: "amount", op: "set" | "add" | "pct", amount: number}} AmountEntry
 * @typedef {Target & {kind: "lock", on: boolean}} LockEntry
 * @typedef {{id: number, kind: "cells", label: string, cells: [number, number, number][]}} CellsEntry
 * @typedef {AmountEntry | LockEntry | CellsEntry} Entry
 * @typedef {import("./plan.js").Plan} Plan
 * @typedef {import("./spread.js").Spread} Spread
 * @typedef {import("./spread.js").Refusal} Refusal
 * @typedef {Spread | Refusal | {ok: true, note: string}} Outcome
 */

/** @param {AmountEntry} entry @param {number} current */
export function targetOf(entry, current) {
  if (entry.op === "set") return entry.amount;
  return entry.op === "add" ? current + entry.amount : Math.round(current * (1 + entry.amount / 100));
}

/** @param {Plan} plan @param {Entry[]} entries */
export function replay(plan, entries) {
  /** @type {Float64Array} */
  let values = Float64Array.from(plan.values);
  const locks = new Uint8Array(values.length);
  /** @type {Outcome[]} */
  const outcomes = entries.map((entry) => {
    if (entry.kind === "cells") {
      for (const [line, month, amount] of entry.cells) values[line * 12 + month] = amount;
      return { ok: true, note: `${count(entry.cells.length)} cells` };
    }
    const node = nodeAt(plan, entry.path);
    if (entry.kind === "lock") {
      for (const c of cellsOf(node, entry.period)) locks[c] = entry.on ? 1 : 0;
      return { ok: true, note: entry.on ? "locked" : "unlocked" };
    }
    const result = spread(plan, values, locks, node, entry.period, targetOf(entry, sum(values, node, entry.period)));
    if (result.ok) values = result.values;
    return result;
  });
  return { values, locks, outcomes };
}

/** @param {Entry} entry */
export function describeEntry(entry) {
  if (entry.kind === "cells") return entry.label;
  const where = `${entry.path.join(", ") || "All offices"}, ${periodName(entry.period)}`;
  if (entry.kind === "lock") return `${where}: ${entry.on ? "locked" : "unlocked"}`;
  if (entry.op === "set") return `${where}: set to ${money(entry.amount)}`;
  const sign = entry.amount < 0 ? "−" : "+";
  return `${where}: ${sign}${entry.op === "pct" ? `${Math.abs(entry.amount)}%` : money(Math.abs(entry.amount))}`;
}

/** @param {Plan} plan @param {ArrayLike<number>} values @returns {[number, number, number][]} */
export function changedCells(plan, values) {
  /** @type {[number, number, number][]} */
  const out = [];
  for (let c = 0; c < values.length; c++)
    if (values[c] !== plan.values[c]) out.push([Math.floor(c / 12), c % 12, values[c]]);
  return out;
}
