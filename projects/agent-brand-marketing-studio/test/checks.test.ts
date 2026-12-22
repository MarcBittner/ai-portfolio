import assert from "node:assert/strict";
import { test } from "node:test";
import { passed, runChecks } from "../src/checks.js";
import { AGENTS, LISTINGS } from "../src/seed.js";
import { CHANNELS, type Channel } from "../src/shared.js";
import { templateWriter } from "../src/writer.js";
import { generate } from "../src/workflow.js";

const rosa = AGENTS[0];
const alder = LISTINGS[0];
const failing = (caption: string) =>
  runChecks({ caption, hashtags: "#x" }, "social", rosa, alder, "v2").filter((c) => !c.ok).map((c) => c.id);
const good = "Come see the covered front porch at 214 Alder Street. $685,000, 3 bed. Sunday 1 to 3 pm.";

test("a grounded, personal caption passes", () => assert.deepEqual(failing(good), []));

test("each bad caption fails the check it should", () => {
  assert.deepEqual(failing(`${good} Now $650k.`), ["facts"]);
  assert.deepEqual(failing(`${good} Perfect for families.`), ["fair"]);
  assert.deepEqual(failing(`${good} A stunning home.`), ["never"]);
  assert.deepEqual(failing("A home with a covered front porch."), ["personal"]);
  assert.deepEqual(runChecks({ caption: good, hashtags: "porch,harbor" }, "social", rosa, alder, "v2").filter((c) => !c.ok).map((c) => c.id), ["tags"]);
  assert.deepEqual(failing(`${good} ${"a".repeat(600)}`), ["length"]);
});

test("template writer v2 passes every check for every listing and channel; v1 is not personal", () => {
  for (const listing of LISTINGS) {
    const agent = AGENTS.find((a) => a.id === listing.agentId)!;
    for (const channel of Object.keys(CHANNELS) as Channel[]) {
      const checks = runChecks(templateWriter({ agent, listing, channel, version: "v2" }), channel, agent, listing, "v2");
      assert.ok(passed(checks), `${listing.id} ${channel}: ${JSON.stringify(checks.filter((c) => !c.ok))}`);
      if (channel === "social") {
        assert.ok(!passed(runChecks(templateWriter({ agent, listing, channel, version: "v1" }), channel, agent, listing, "v1")));
      }
    }
  }
});

const brief = { agent: rosa, listing: alder, channel: "social" as const, version: "v2" as const };

test("a failed model draft is repaired once", async () => {
  const replies = [{ caption: `${good} Great for kids.`, hashtags: "#a" }, { caption: good, hashtags: "#a" }];
  const r = await generate(brief, async () => ({ text: JSON.stringify(replies.shift()), label: "stub" }));
  assert.equal(r.writer, "stub");
  assert.equal(r.firstPass, false);
  assert.ok(passed(r.checks));
  assert.ok(r.steps.some((s) => s.name === "Repair"));
});

test("a reply in the wrong shape falls back to the template writer", async () => {
  const r = await generate(brief, async () => ({ text: "Sure! Here is a post.", label: "stub" }));
  assert.match(r.writer, /template/);
  assert.ok(passed(r.checks));
});
