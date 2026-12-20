import { test } from "node:test";
import assert from "node:assert/strict";
import { Sandbox } from "../src/sandbox.ts";

const rulesFor = (name: Parameters<Sandbox["run"]>[0]) => {
  const sb = new Sandbox();
  sb.run(name);
  return sb.rules.alerts.map((a) => a.rule);
};

test("ordinary traffic raises no alert", () => {
  const sb = new Sandbox();
  sb.traffic(3000);
  assert.equal(sb.rules.alerts.length, 0);
  assert.ok(sb.ledger.verify().ok);
});

test("a bot burst trips play velocity", () => assert.ok(rulesFor("bot-burst").includes("play-velocity")));
test("cash-out with no play trips the wash rule", () => assert.deepEqual(rulesFor("cashout-wash"), ["cashout-without-play"]));
test("four accounts on one device trip the ring rule for each account", () => {
  const sb = new Sandbox();
  sb.run("device-ring");
  assert.equal(sb.rules.alerts.filter((a) => a.rule === "shared-device-ring").length, 4);
});
test("a chargeback after payout is flagged with the deposit, payout and reversal as evidence", () => {
  const sb = new Sandbox();
  sb.run("chargeback");
  const a = sb.rules.alerts.find((x) => x.rule === "chargeback-after-redeem");
  assert.ok(a);
  assert.equal(a.evidence.length, 3);
  assert.ok(a.evidence.every((id) => sb.ledger.entries.some((e) => e.id === id)));
});
test("a double-submitted payout pays once and raises no alert", () => {
  const sb = new Sandbox();
  sb.run("double-submit");
  assert.equal(sb.replays, 1);
  assert.equal(sb.rejected.length, 1);
  assert.equal(sb.rules.alerts.length, 0);
});
