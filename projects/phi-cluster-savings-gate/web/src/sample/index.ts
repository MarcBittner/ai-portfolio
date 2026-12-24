import type { Inputs } from "../engine/plan";
import changes from "./changes.yaml?raw";
import cluster from "./cluster.yaml?raw";
import prices from "./prices.csv?raw";
import usage from "./usage.csv?raw";

export const sample: Inputs = {
  cluster, usage, prices, proposals: changes,
  commitment: 28, discount: 0.27, days: 6, criticalLabel: "tier=critical", phiLabel: "data-class=phi",
};
/** What the cost tool ticks by default: every change that passes when it is checked alone. */
export const sampleTicked = ["claims-batch-cpu", "risk-scoring-cpu", "report-builder-spot", "converter-budget"];
