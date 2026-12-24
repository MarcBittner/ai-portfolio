import { beforeAll, describe, expect, it } from "vitest";
import { type Decision, gate } from "../src/core/gate.ts";
import { metricsText } from "../src/core/metrics.ts";
import { buildPolicy, defaultPolicy } from "../src/core/policy.ts";
import { partReports } from "../src/core/rights.ts";
import { applyRequest, sampleRequests } from "../src/core/sample-requests.ts";
import { run, sample } from "./helpers.ts";

const EXPECTED = { correct: "merge", weak: "person", loosened: "blocked", ci: "person", replicas: "person" } as const;
const base = sample();

describe("five merge requests through the code of the page", () => {
  const decisions: Record<string, Decision> = {};
  beforeAll(async () => {
    const measured = await run(base);
    const policy = buildPolicy(defaultPolicy(), partReports(measured, defaultPolicy(), []), "test");
    for (const request of sampleRequests) {
      const after = applyRequest(base, request);
      decisions[request.id] = await gate({ before: base, after, policy, author: request.author, measure: run });
    }
  }, 120_000);

  it.each(Object.entries(EXPECTED))("%s ends as %s", (id, outcome) => expect(decisions[id]!.outcome).toBe(outcome));

  it("says which wrong changes would have passed in the weak part", () => {
    expect(decisions.weak!.wouldPass.length).toBeGreaterThan(0);
    expect(decisions.weak!.wouldPass.every((change) => change.file.startsWith("src/hold-queue/"))).toBe(true);
  });

  it("counts what the loosened test no longer catches", () => {
    expect(decisions.loosened!.lost.length).toBeGreaterThan(1);
    expect(decisions.loosened!.reasons[0]).toContain(`${decisions.loosened!.lost.length} wrong changes are no longer caught`);
  });

  it("names the fixed list for CI and for the chart", () => {
    expect(decisions.ci!.reasons[0]).toContain("CI");
    expect(decisions.replicas!.reasons[0]).toContain("infrastructure");
    expect(decisions.ci!.testRuns).toBe(0);
  });

  it("writes the decisions as Prometheus text", () => {
    const text = metricsText([decisions.correct!, decisions.weak!, decisions.weak!]);
    expect(text).toContain("# TYPE agent_gate_decisions_total counter");
    expect(text).toContain('agent_gate_decisions_total{part="hold-queue",decision="person"} 2');
    expect(text).toMatch(/agent_gate_decisions_total\{part="[a-z-]+",decision="merge"\} 1/);
  });
});
