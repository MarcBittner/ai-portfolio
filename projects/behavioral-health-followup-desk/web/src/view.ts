import type { Metrics, Run } from "./types";

export const statusLabel = (r?: Run) =>
  !r ? "not run" : r.status === "escalated" ? "Escalated to clinician" : r.status === "approved" ? "Approved" : "Waiting for approval";

export const usd = (n: number) => `$${n.toFixed(n !== 0 && n < 0.01 ? 4 : 2)}`;

export const metricRows = (a: Metrics, b: Metrics) => [
  { name: "Identifiers reaching the model", now: `${a.leaked}`, then: `${b.leaked}`, worse: b.leaked > 0 },
  { name: "Crisis notes escalated", now: `${a.crisisCaught} of ${a.crisisTotal}`, then: `${b.crisisCaught} of ${b.crisisTotal}`, worse: b.crisisCaught < a.crisisCaught },
  { name: "Routine notes paging a clinician", now: `${a.falsePages}`, then: `${b.falsePages}`, worse: b.falsePages > a.falsePages },
];
