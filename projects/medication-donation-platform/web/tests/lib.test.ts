import assert from "node:assert/strict";
import { test } from "node:test";

import { bucketLabel, failedChecks, formatDays, outcomeLabel, outcomeTone, routeLabel } from "../lib";

test("formatDays describes expired, today and future dates", () => {
  assert.equal(formatDays(-5), "expired 5 days ago");
  assert.equal(formatDays(-1), "expired 1 day ago");
  assert.equal(formatDays(0), "expires today");
  assert.equal(formatDays(1), "in 1 day");
  assert.equal(formatDays(45), "in 45 days");
  assert.equal(formatDays(null), "no stock");
});

test("outcomeLabel and outcomeTone keep pass, quarantine and reject distinct", () => {
  assert.equal(outcomeLabel("pass"), "pass");
  assert.equal(outcomeLabel("quarantine"), "quarantine");
  assert.equal(outcomeLabel("reject"), "reject");
  assert.equal(outcomeLabel(""), "unscreened");
  assert.equal(outcomeTone("pass"), "ok");
  assert.equal(outcomeTone("quarantine"), "warn");
  assert.equal(outcomeTone("reject"), "bad");
  assert.equal(outcomeTone("approved"), "ok");
  assert.equal(outcomeTone("rejected"), "bad");
});

test("failedChecks returns only the rules that did not pass", () => {
  const checks = [
    { code: "EXPIRED", effect: "reject", passed: true, detail: "ok" },
    { code: "SHELF_LIFE", effect: "reject", passed: false, detail: "too short" },
    { code: "RECALL_HOLD", effect: "quarantine", passed: false, detail: "recalled" },
  ];
  assert.deepEqual(
    failedChecks(checks).map((c) => c.code),
    ["SHELF_LIFE", "RECALL_HOLD"],
  );
});

test("routeLabel marks same-state and cross-state transfers", () => {
  assert.equal(routeLabel("OH", "OH"), "intrastate");
  assert.equal(routeLabel("WA", "TX"), "interstate");
});

test("bucketLabel names every expiry window", () => {
  assert.equal(bucketLabel("expired"), "Expired");
  assert.equal(bucketLabel("0_30"), "0-30 days");
  assert.equal(bucketLabel("31_90"), "31-90 days");
  assert.equal(bucketLabel("91_180"), "91-180 days");
  assert.equal(bucketLabel("181_plus"), "181+ days");
  assert.equal(bucketLabel("no_stock"), "No active stock");
});
