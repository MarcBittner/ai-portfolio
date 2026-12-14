import type { Spec } from "./model.js";

const markets = (a: number, b: number, c: number) => [
  { name: "North America", share: 0.5, rtt: { "us-central1": 28, "us-east4": 22, "europe-west1": 95 } },
  { name: "Europe", share: 0.3, rtt: { "us-central1": 105, "us-east4": 82, "europe-west1": a } },
  { name: "Asia Pacific", share: 0.2, rtt: { "us-central1": b, "us-east4": c, "europe-west1": 170 } },
];

export const SAMPLES: Record<string, Spec> = {
  "launch-day": {
    title: "Launch day: 3 regions, 600k concurrent streams, survives a region loss",
    regions: [
      { name: "us-central1", peak: 180000, zones: 3, cpuQuota: 2400 },
      { name: "us-east4", peak: 220000, zones: 3, cpuQuota: 2400 },
      { name: "europe-west1", peak: 200000, zones: 3, cpuQuota: 2400 },
    ],
    markets: markets(18, 130, 150),
    p99BudgetMs: 220, maxSessionSec: 7200, drainSec: 600, rampPerSec: 800, podStartSec: 25, surviveRegionLoss: true, minReplicasPerZone: 4,
  },
  "cheap-two-zone": {
    title: "Cost-cut proposal: two zones, short drain, no region-loss headroom",
    regions: [
      { name: "us-central1", peak: 180000, zones: 2, cpuQuota: 600 },
      { name: "us-east4", peak: 220000, zones: 3, cpuQuota: 600 },
      { name: "europe-west1", peak: 200000, zones: 3, cpuQuota: 600 },
    ],
    markets: markets(18, 130, 150),
    p99BudgetMs: 220, maxSessionSec: 7200, drainSec: 30, rampPerSec: 800, podStartSec: 25, surviveRegionLoss: false, minReplicasPerZone: 2,
  },
  "tight-latency": {
    title: "Tight latency: 120 ms p99 budget with no Asia-Pacific region",
    regions: [
      { name: "us-central1", peak: 180000, zones: 3, cpuQuota: 2400 },
      { name: "us-east4", peak: 220000, zones: 3, cpuQuota: 2400 },
      { name: "europe-west1", peak: 200000, zones: 3, cpuQuota: 2400 },
    ],
    markets: markets(18, 130, 150),
    p99BudgetMs: 120, maxSessionSec: 7200, drainSec: 600, rampPerSec: 4000, podStartSec: 70, surviveRegionLoss: true, minReplicasPerZone: 4,
  },
};
