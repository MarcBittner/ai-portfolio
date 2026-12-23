import assert from "node:assert/strict";
import { test } from "node:test";
import { App } from "../src/app.js";
import { CHANGES, runChecks } from "../src/checks.js";
import { loadTest } from "../src/loadtest.js";
import { freshServices } from "../src/model.js";
import { plan, runCall, startNight, healthy } from "../src/night.js";

const change = (id: string) => CHANGES.find((c) => c.id === id)!;
const failed = (id: string) => runChecks(freshServices(), change(id)).checks.filter((c) => !c.pass).map((c) => c.name);

test("the platform is not ready before scaling, and is after C-5 ships", () => {
  assert.equal(loadTest(freshServices()).ready, false);
  const app = new App();
  assert.equal(app.act("ship", "C-5").status, 200);
  app.act("loadtest");
  assert.equal(app.view().report!.ready, true);
});

test("each unsafe change fails on its own check", () => {
  assert.deepEqual(failed("C-1"), ["Room at forecast peak"]);
  assert.deepEqual(failed("C-2"), ["Room at forecast peak"]);
  assert.deepEqual(failed("C-3"), ["Can be rolled back", "Error budget"]);
  assert.deepEqual(failed("C-4"), ["Least privilege"]);
  assert.deepEqual(failed("C-5"), []);
});

test("the server refuses to ship a blocked change", () => {
  const app = new App();
  assert.equal(app.act("ship", "C-4").status, 409);
  assert.equal(app.view().changes.find((c) => c.id === "C-4")!.shipped, false);
});

test("a change over the cost ceiling is blocked", () => {
  const big = { ...change("C-5"), replicas: { manifest: 30, entitlements: 24 } };
  assert.equal(runChecks(freshServices(), big).checks.find((c) => c.name === "Cost ceiling")!.pass, false);
});

test("tools refuse anything outside their limits", () => {
  const night = startNight(freshServices());
  const before = structuredClone(night.services);
  for (const call of [
    { tool: "run_shell", args: { command: "rm -rf /" } },
    { tool: "scale_service", args: { service: "manifest", replicas: 500 } },
    { tool: "scale_service", args: { service: "manifest", replicas: 1 } },
    { tool: "scale_service", args: { service: "toString", replicas: 9 } },
    { tool: "set_cache_seconds", args: { seconds: 60 } },
    { tool: "rollback_release", args: { service: "checkout" } },
  ]) assert.equal(runCall(night, call, "You").ok, false, call.tool);
  assert.deepEqual(night.services, before);
});

for (const scaled of [false, true]) {
  test(`the agent clears the night, asking before the rollback (scaled first: ${scaled})`, () => {
    const app = new App();
    if (scaled) app.act("ship", "C-5");
    app.act("start");
    let approvals = 0;
    for (let i = 0; i < 12 && app.view().night!.next; i++) {
      const needs = app.view().night!.next!.needsApproval;
      if (needs) approvals++;
      app.act(needs ? "approve" : "agent");
    }
    const night = app.view().night!;
    assert.equal(night.over && night.healthy, true);
    assert.equal(approvals, 1);
    assert.ok(night.log.every((l) => l.by === "Alarm" || l.ok));
  });
}

test("plan is empty once the night is over", () => {
  const night = startNight(freshServices());
  for (let call = plan(night); call; call = plan(night)) assert.equal(runCall(night, call, "Agent", true).ok, true);
  assert.equal(healthy(night), true);
});

test("the k6 script carries a threshold for every service", () => {
  const script = new App().k6();
  for (const id of Object.keys(freshServices())) assert.ok(script.includes(`http_req_duration{scenario:${id}}`));
});
