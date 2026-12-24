import type { MeasuredChange, Measurement } from "../engine/measure.ts";

export interface Weakened {
  /** Caught on the old code with the old tests, not caught with the edited ones. */
  lost: MeasuredChange[];
  /** Tests that passed on the old code and, as edited, fail on it: the request changes what is demanded. */
  redefined: string[];
}

export function weakened(oldTests: Measurement, editedTests: Measurement): Weakened {
  const caught = (change: MeasuredChange) => change.result === "caught" || change.result === "timed out";
  const now = new Map(editedTests.changes.map((change) => [change.key, change]));
  const lost = oldTests.changes.filter(caught).map((change) => now.get(change.key)).filter((change) => change !== undefined && !caught(change)) as MeasuredChange[];
  const bad = new Set([...editedTests.failing, ...editedTests.unstable].map((test) => test.key));
  return { lost, redefined: oldTests.tests.filter((test) => bad.has(test.key) || bad.has(test.file)).map((test) => test.key) };
}
