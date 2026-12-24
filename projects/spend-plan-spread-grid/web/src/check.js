import { cumulative } from "./plan.js";

/**
 * @typedef {{kind: "closed" | "held", line: number, month: number, amount: number}} CellBreak
 * @typedef {{kind: "allotment", office: string, quarter: number, amount: number}} AllotmentBreak
 * @typedef {CellBreak | AllotmentBreak} Break
 */

/**
 * What the server will refuse, measured against the published plan. src/spendplan/rules.py holds the same rules.
 * @param {import("./plan.js").Plan} plan @param {ArrayLike<number>} proposed @returns {Break[]}
 */
export function findBreaks(plan, proposed) {
  /** @type {Break[]} */
  const breaks = [];
  for (let c = 0; c < proposed.length; c++) {
    const [line, month] = [Math.floor(c / 12), c % 12];
    if (month < plan.closed) {
      if (proposed[c] !== plan.values[c])
        breaks.push({ kind: "closed", line, month, amount: Math.abs(proposed[c] - plan.values[c]) });
    } else if (proposed[c] < plan.held[c] && proposed[c] < plan.values[c]) {
      breaks.push({ kind: "held", line, month, amount: plan.held[c] - proposed[c] });
    }
  }
  const before = cumulative(plan, plan.values);
  for (const over of overAllotment(plan, proposed)) {
    const published = (before.get(over.office)?.[over.quarter] ?? 0) - plan.allotments[over.office][over.quarter];
    if (over.amount > published) breaks.push({ kind: "allotment", ...over });
  }
  return breaks;
}

/** Every quarter end where an office plans more than its allotment, old or new.
 * @param {import("./plan.js").Plan} plan @param {ArrayLike<number>} values */
export function overAllotment(plan, values) {
  const totals = cumulative(plan, values);
  return Object.entries(plan.allotments).flatMap(([office, limits]) =>
    limits.flatMap((limit, quarter) => {
      const amount = (totals.get(office)?.[quarter] ?? 0) - limit;
      return amount > 0 ? [{ office, quarter, amount }] : [];
    }),
  );
}
