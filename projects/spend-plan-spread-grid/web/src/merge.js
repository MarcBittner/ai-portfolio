import { findBreaks, overAllotment } from "./check.js";
import { changedCells, replay } from "./draft.js";

/**
 * @typedef {import("./plan.js").Plan} Plan
 * @typedef {import("./draft.js").Entry} Entry
 * @typedef {object} Option
 * @property {"replay" | "merge" | "mine"} key
 * @property {Entry[]} entries the draft this option leaves behind
 * @property {Float64Array} values
 * @property {import("./check.js").Break[]} breaks what the server would refuse
 * @property {{office: string, quarter: number, amount: number}[]} open allotments still exceeded
 * @property {number} total
 * @property {number} lost how far the plan's total misses the change the draft asked for
 * @property {number} contested cells both sides changed
 * @property {number} refused entries that no longer fit
 */

/**
 * Three ways to bring a draft onto a plan someone else has published since, with the result of each.
 * @param {Plan} old @param {Plan} latest @param {Entry[]} entries @returns {Option[]}
 */
export function options(old, latest, entries) {
  const draft = replay(old, entries).values;
  const mine = changedCells(old, draft);
  const contested = mine.filter(([l, m]) => latest.values[l * 12 + m] !== old.values[l * 12 + m]).length;
  const wanted = total(latest.values) + total(draft) - total(old.values);

  /** @param {Option["key"]} key @param {Entry[]} next @returns {Option} */
  const option = (key, next) => {
    const { values, outcomes } = replay(latest, next);
    return {
      key, entries: next, values, contested,
      breaks: findBreaks(latest, values),
      open: overAllotment(latest, values),
      total: total(values),
      lost: total(values) - wanted,
      refused: outcomes.filter((o) => !o.ok).length,
    };
  };
  const id = Math.max(0, ...entries.map((e) => e.id)) + 1;
  /** @param {string} label @param {[number, number, number][]} cells @returns {Entry[]} */
  const asCells = (label, cells) => [{ id, kind: "cells", label, cells }];
  return [
    option("replay", entries),
    option("merge", asCells("Merged cell by cell", mine.filter(([l, m]) => latest.values[l * 12 + m] === old.values[l * 12 + m]))),
    option("mine", asCells("My cells kept as they were", mine)),
  ];
}

/** @param {ArrayLike<number>} values */
function total(values) {
  let t = 0;
  for (let i = 0; i < values.length; i++) t += values[i];
  return t;
}
