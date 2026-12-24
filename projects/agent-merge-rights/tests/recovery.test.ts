import { readFileSync } from "node:fs";
import { join } from "node:path";
import { beforeAll, describe, expect, it } from "vitest";
import { compare } from "../src/core/compare.ts";
import { buildPolicy, defaultPolicy, readPolicy } from "../src/core/policy.ts";
import { headline, type MergeRequest, nextChange, outlook, partReports, reachable } from "../src/core/rights.ts";
import { addTest, fixFlaky, makeFlaky, storedTests } from "../src/core/sample-tests.ts";
import { codeOwners, nextTests, rightsFile } from "../src/core/takeaway.ts";
import type { Measurement } from "../src/engine/measure.ts";
import { ROOT, run, sample, SAMPLE } from "./helpers.ts";

const requests = (JSON.parse(readFileSync(join(SAMPLE, "history.json"), "utf8")) as { requests: MergeRequest[] }).requests;
const policy = defaultPolicy();
const files = sample();
let measured: Measurement;
beforeAll(async () => { measured = await run(files); }, 60_000);

const right = (from: Measurement, name: string) => partReports(from, policy, requests).find((part) => part.name === name)!;

describe("a test that depends on the time", () => {
  it("is found and named, the part loses its right, and the stored patch gives it back", async () => {
    const flaky = await run(makeFlaky(files));
    expect(flaky.unstable.map((test) => test.key)).toEqual(["src/webhooks/delivery.test.ts > plans the next try within the same minute"]);
    expect(right(flaky, "webhooks")).toMatchObject({ right: "person", verdict: "unstable test" });
    expect(right(flaky, "webhooks").why).toContain("plans the next try within the same minute");
    expect(right(flaky, "caller-verification").right).toBe("agents");
    expect(right(await run(fixFlaky(makeFlaky(files))), "webhooks").right).toBe("agents");
  });
});

describe("which test next", () => {
  it("promises for three tests exactly what three tests bring", async () => {
    const view = outlook(partReports(measured, policy, requests), requests, policy);
    const promised = reachable(view, 3);
    expect(promised.tests).toBe(3);
    let improved = files;
    for (const { testFile, code } of storedTests) improved = { ...improved, [testFile]: addTest(improved[testFile]!, code) };
    const parts = partReports(await run(improved), policy, requests);
    expect(outlook(parts, requests, policy).covered).toBe(promised.covered);
    expect(headline(parts, outlook(parts, requests, policy))).toMatch(/^In 4 of 7 parts of this repository\. That covers \d+ % of the last 200 merge requests\./);
  });

  it("leads through the promised tests one after the other, each with a stored test", async () => {
    let improved = files;
    let now = measured;
    const places: string[] = [];
    for (let step = 0; step < 3; step += 1) {
      const parts = partReports(now, policy, requests);
      const change = nextChange(outlook(parts, requests, policy), parts)!;
      places.push(change.place);
      const { testFile, code } = storedTests.find((one) => one.file === change.file && one.place === change.place)!;
      improved = { ...improved, [testFile]: addTest(improved[testFile]!, code) };
      now = await run(improved);
      expect(now.changes.find((one) => one.key === change.key)!.result).toBe("caught");
    }
    expect(places[0]).toBe("tick");
    expect(new Set(places).size).toBe(3);
  });

  it("puts the test for the transfer timeout first", () => {
    const view = outlook(partReports(measured, policy, requests), requests, policy);
    expect(view.tests[0]).toMatchObject({ part: "call-transfer", place: "tick" });
    expect(nextTests(view)).toContain("1. call-transfer: a test for `tick`");
  });

  it("counts a request only if every file in it is allowed", () => {
    const one = (...paths: string[]): MergeRequest[] => [{ id: "1", title: "", author: "", files: paths }];
    const parts = partReports(measured, policy, []);
    const covered = (list: MergeRequest[]) => outlook(parts, list, policy).covered;
    expect(covered(one("src/webhooks/events.ts", "src/caller-verification/risk.ts"))).toBe(1);
    expect(covered(one("src/webhooks/events.ts", "src/hold-queue/queue.ts"))).toBe(0);
    expect(covered(one("src/webhooks/events.ts", "package.json"))).toBe(0);
    expect(covered(one("src/webhooks/limits.json"))).toBe(0);
  });
});

describe("changes marked as same behaviour", () => {
  it("leave the count only with a reason, and stay visible", () => {
    const before = right(measured, "metrics");
    const change = before.through[0]!;
    const marked = { ...policy, sameBehaviour: [{ change: change.key, reason: "No input reaches this" }] };
    const after = partReports(measured, marked, []).find((part) => part.name === "metrics")!;
    expect(after.tried).toBe(before.tried - 1);
    expect(after.caught).toBe(before.caught);
    expect(after.same).toEqual([{ change, reason: "No input reaches this" }]);
    expect(readPolicy(rightsFile(marked)).sameBehaviour).toHaveLength(1);
    expect(() => readPolicy(rightsFile({ ...policy, sameBehaviour: [{ change: change.key, reason: " " }] }))).toThrow("without a reason");
  });
});

describe("what the reader takes home", () => {
  it("asks no owner for allowed parts, and always one for the fixed list", () => {
    const text = codeOwners(buildPolicy(policy, partReports(measured, policy, []), "today"), "@platform");
    const [open, fixed] = text.split("[Always a person]") as [string, string];
    expect(open.split("\n")).toContain("!/src/webhooks/");
    expect(open).not.toContain("hold-queue");
    expect(fixed).toContain("/.gitlab-ci.yml");
    expect(fixed).toContain("/agent-rights/");
  });
});

describe("against the real Stryker", () => {
  it("agrees on at least 95 % of the changes both tools make", () => {
    const { pairs } = compare(measured, readFileSync(join(ROOT, "docs/stryker-report.json"), "utf8"));
    const through = pairs.filter((pair) => pair.theirs.result === "got through" || pair.theirs.result === "not reached");
    expect(pairs.length).toBeGreaterThan(300);
    expect(through.length).toBeGreaterThan(80);
    expect(pairs.filter((pair) => pair.agree).length / pairs.length).toBeGreaterThanOrEqual(0.95);
  });
});
