import type { Flow, FlowName, Release } from "./gate.js";

const flow = (name: FlowName, success: number, baseline: number, p95Ms: number, p95BudgetMs: number): Flow => ({
  name,
  success,
  baseline,
  p95Ms,
  p95BudgetMs,
});

const checks = (ui: "passed" | "skipped") => [
  { name: "unit tests", status: "passed" as const },
  { name: "bid flow UI test", status: ui },
  { name: "app size budget", status: "passed" as const },
];

export function sampleReleases(): Release[] {
  return [
    {
      platform: "ios",
      version: "8.14.0",
      stage: 10,
      sessions: 18400,
      crashFree: 99.87,
      flows: [
        flow("Join live stream", 99.41, 99.38, 1840, 2500),
        flow("Place bid", 99.72, 99.7, 310, 600),
        flow("Checkout", 98.9, 98.95, 1220, 2000),
      ],
      checks: checks("passed"),
      staleDependencies: [{ name: "analytics SDK", behind: "1 minor version", security: false }],
      rollbackReady: true,
    },
    {
      platform: "android",
      version: "8.14.0",
      stage: 25,
      sessions: 31250,
      crashFree: 99.18,
      flows: [
        flow("Join live stream", 99.2, 99.25, 2130, 2500),
        flow("Place bid", 96.1, 99.55, 940, 600),
        flow("Checkout", 98.7, 98.8, 1430, 2000),
      ],
      checks: checks("skipped"),
      staleDependencies: [],
      rollbackReady: true,
    },
    {
      platform: "web",
      version: "2026.51.2",
      stage: 50,
      sessions: 52900,
      crashFree: 99.93,
      flows: [
        flow("Join live stream", 99.5, 99.47, 1610, 2500),
        flow("Place bid", 99.61, 99.66, 280, 600),
        flow("Checkout", 98.62, 99.1, 2380, 2000),
      ],
      checks: checks("passed"),
      staleDependencies: [{ name: "payment form library", behind: "2 patch versions", security: true }],
      rollbackReady: true,
    },
  ];
}
