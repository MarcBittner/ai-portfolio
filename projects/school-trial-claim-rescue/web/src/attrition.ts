/** Highest difference in loss between groups (points) that still counts as low, for 0, 1, 2 ... % lost overall.
 *  What Works Clearinghouse standards; engine.test.ts checks each row against the bias model behind the tables. */
export const CAUTIOUS = [
  5.7, 5.8, 5.9, 5.9, 6.0, 6.1, 6.2, 6.3, 6.3, 6.3, 6.3, 6.2, 6.2, 6.1, 6.0, 5.9, 5.9, 5.8, 5.7, 5.5, 5.4, 5.3, 5.2, 5.1, 4.9,
  4.8, 4.7, 4.5, 4.4, 4.3, 4.1, 4.0, 3.8, 3.6, 3.5, 3.3, 3.2, 3.1, 2.9, 2.8, 2.6, 2.5, 2.3, 2.1, 2.0, 1.8, 1.6, 1.5, 1.3, 1.2,
  1.0, 0.9, 0.7, 0.6, 0.4, 0.3, 0.2, 0.0,
];
export const OPTIMISTIC = [
  10.0, 10.1, 10.2, 10.3, 10.4, 10.5, 10.7, 10.8, 10.9, 10.9, 10.9, 10.9, 10.9, 10.8, 10.8, 10.7, 10.6, 10.5, 10.3, 10.2, 10.0,
  9.9, 9.7, 9.5, 9.4, 9.2, 9.0, 8.8, 8.6, 8.4, 8.2, 8.0, 7.8, 7.6, 7.4, 7.2, 7.0, 6.7, 6.5, 6.3, 6.0, 5.8, 5.6, 5.3, 5.1, 4.9,
  4.6, 4.4, 4.2, 3.9, 3.7, 3.5, 3.2, 3.0, 2.8, 2.6, 2.3, 2.1, 1.9, 1.6, 1.4, 1.1, 0.9, 0.7, 0.5, 0.3,
];
export type Boundary = "cautious" | "optimistic";

/** Allowed difference at an overall rate, read between the whole percents of the table; null past its end. */
export function allowedDifference(overall: number, boundary: Boundary): number | null {
  const table = boundary === "cautious" ? CAUTIOUS : OPTIMISTIC;
  const i = Math.floor(overall);
  if (i >= table.length - 1) return overall === table.length - 1 ? table[i] : null;
  return table[i] + (table[i + 1] - table[i]) * (overall - i);
}

export function attrition(tool: number, lostTool: number, comparison: number, lostComparison: number, boundary: Boundary) {
  const overall = (100 * (lostTool + lostComparison)) / (tool + comparison);
  const differential = Math.abs((100 * lostTool) / tool - (100 * lostComparison) / comparison);
  const allowed = allowedDifference(overall, boundary);
  return { tool, lostTool, comparison, lostComparison, overall, differential, allowed, low: allowed !== null && differential <= allowed + 1e-9 };
}
export type Attrition = ReturnType<typeof attrition>;
