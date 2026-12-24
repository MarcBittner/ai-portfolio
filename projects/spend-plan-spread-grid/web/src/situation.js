import { overAllotment } from "./check.js";
import { money, plural } from "./plan.js";

/** @typedef {import("./plan.js").Plan} Plan */

/** The breach to work on first: a year allotment before a quarter. @param {Plan} plan @param {ArrayLike<number>} values */
export function problem(plan, values) {
  const over = overAllotment(plan, values);
  return over.find((o) => o.quarter === 3) ?? over[0];
}

/** The headline, for the published plan or for the draft on top of it. @param {Plan} plan @param {ArrayLike<number>} values */
export function situation(plan, values) {
  const drafted = plan.values.some((v, c) => v !== values[c]);
  const over = problem(plan, values);
  if (over) {
    const limit = over.quarter === 3 ? "year allotment" : `allotment through Q${over.quarter + 1}`;
    const what = over.quarter === 3 ? "Cut the total" : "Move money to later months";
    return drafted
      ? `With your draft, ${over.office} is still ${money(over.amount)} over its ${limit}.`
      : `${over.office} is planned ${money(over.amount)} over its ${limit}. ${what} without going below money already obligated or committed.`;
  }
  if (drafted && problem(plan, plan.values)) return "Your draft brings every office within its allotment. It is not published yet.";
  const short = plan.held.filter((h, c) => c % 12 >= plan.closed && values[c] < h).length;
  if (short) return `${plural(short, "cell is", "cells are")} planned below money already obligated or committed.`;
  if (!Object.keys(plan.allotments).length) return "No allotment is given. Held money and closed months still limit a new total.";
  return `${plan.lines.some(([office]) => !Object.hasOwn(plan.allotments, office)) ? "Every office with an allotment is within it" : "Every office is within its allotment"}. Select a row and type a new total.`;
}
