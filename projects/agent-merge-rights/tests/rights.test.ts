import { beforeAll, describe, expect, it } from "vitest";
import { defaultPolicy, protectedBy } from "../src/core/policy.ts";
import { furtherCatches, judge, type PartReport, partReports, wilsonLow } from "../src/core/rights.ts";
import type { Measurement } from "../src/engine/measure.ts";
import { run, sample } from "./helpers.ts";

const rule = { limit: 0.8, minTried: 30 };

describe("the rule", () => {
  it("uses the lower end of the 95 % Wilson interval", () => {
    expect(wilsonLow(6, 6)).toBeCloseTo(0.61, 2);
    expect(wilsonLow(45, 50)).toBeCloseTo(0.786, 3);
    expect(wilsonLow(0, 0)).toBe(0);
  });

  it("says too little to judge for 6 of 6, and for 29 of 29", () => {
    expect(judge(6, 6, rule)).toBe("too little");
    expect(judge(29, 29, rule)).toBe("too little");
    expect(judge(30, 30, rule)).toBe("allowed");
  });

  it("is strict at the limit", () => {
    expect(judge(45, 50, rule)).toBe("below the limit");
    expect(judge(46, 50, rule)).toBe("allowed");
  });

  it("knows the smallest number of further catches", () => {
    expect(furtherCatches(40, 50, rule)).toBe(6);
    expect(furtherCatches(46, 50, rule)).toBe(0);
    expect(furtherCatches(6, 6, rule)).toBeNull();
  });
});

describe("paths that never qualify", () => {
  it.each([
    [".gitlab-ci.yml", "CI"], ["ci/build.yml", "CI"], ["CODEOWNERS", "rights"], ["agent-rights/rights.json", "rights"],
    ["charts/phone-agent/values.yaml", "infrastructure"], ["infra/main.tf", "infrastructure"], ["Dockerfile", "infrastructure"],
    [".env.production", "secrets"], ["config/secrets/key.txt", "secrets"], ["src/payment-capture/capture.ts", "payments"], ["src/Billing/a.ts", "payments"],
    ["vitest.config.ts", "CI"], ["packages/a/package.json", "CI"],
  ])("%s is %s", (path, category) => expect(protectedBy(path, defaultPolicy())).toBe(category));
  it("leaves ordinary code alone", () => expect(protectedBy("src/webhooks/delivery.ts", defaultPolicy())).toBeNull());
});

describe("the sample, measured", () => {
  let measured: Measurement;
  let parts: Record<string, PartReport>;
  beforeAll(async () => {
    measured = await run(sample());
    parts = Object.fromEntries(partReports(measured, defaultPolicy(), []).map((part) => [part.name, part]));
  }, 60_000);

  it("refuses the part with full line coverage and empty checks", () => {
    const lines = measured.lines["src/reports/daily.ts"]!;
    expect(lines.covered).toBe(lines.total);
    expect(parts.reports!.right).toBe("person");
    expect(parts.reports!.caught / parts.reports!.tried).toBeLessThan(0.3);
  });

  it("grants the two well tested parts and no other", () => {
    expect(Object.values(parts).filter((part) => part.right === "agents").map((part) => part.name)).toEqual(["caller-verification", "webhooks"]);
    for (const part of Object.values(parts)) expect(part.tried, part.name).toBeGreaterThanOrEqual(30);
  });

  it("finds the timeout that no test checks, in a file with every line covered", () => {
    const lines = measured.lines["src/call-transfer/transfer.ts"]!;
    expect(lines.covered).toBe(lines.total);
    expect(parts["call-transfer"]!.worst?.sentence).toBe("Transfer timeout 20 s to 200 s: no test fails.");
  });

  it("never lets payments qualify, whatever the number", () => {
    const perfect = { ...measured, changes: measured.changes.map((change) => ({ ...change, result: "caught" as const })) };
    const payments = partReports(perfect, defaultPolicy(), []).find((part) => part.name === "payment-capture")!;
    expect(payments.verdict).toBe("protected");
    expect(payments.right).toBe("person");
  });

  it("stops a loop that never ends, counts it as caught, and finishes the rest", () => {
    const stuck = measured.changes.filter((change) => change.result === "timed out");
    expect(stuck.map((change) => change.after)).toContain("attempt -= 1");
    expect(measured.changes.every((change) => change.result !== undefined)).toBe(true);
    expect(parts.webhooks!.timedOut).toBeGreaterThanOrEqual(1);
  });

  it("saves test runs, and counts them", () => {
    expect(measured.runs.done).toBeLessThan(measured.runs.withoutPlan / 10);
  });
});
