import assert from "node:assert/strict";
import test from "node:test";

import { cloneConfig, formatScore, shortHash, stepCounts, validateConfigClient } from "../dist/logic.js";

const TOOLS = [
  { id: "match_intel", module: "intel", write: false },
  { id: "rank_exposures", module: "exposure", write: false },
  { id: "assemble_briefing", module: "risk", write: false },
  { id: "publish_package", module: "exposure", write: true },
];

const VALID = {
  id: "hunt-agent",
  name: "Hunt package agent",
  scope: "tenant",
  modules: ["intel", "exposure"],
  tools: ["match_intel", "rank_exposures", "publish_package"],
  require_approval: true,
  quarantine_untrusted_text: true,
  model: "local",
  max_steps: 8,
};

test("valid configuration has no client errors", () => {
  assert.deepEqual(validateConfigClient(VALID, TOOLS), []);
});

test("write tool without approval is refused", () => {
  const config = { ...VALID, require_approval: false };
  const errors = validateConfigClient(config, TOOLS);
  assert.ok(errors.some((e) => e.includes("publish_package requires human approval")));
});

test("quarantine cannot be off while intel is enabled", () => {
  const config = { ...VALID, quarantine_untrusted_text: false };
  const errors = validateConfigClient(config, TOOLS);
  assert.ok(errors.some((e) => e.includes("quarantine")));
});

test("tool needs its module and known names", () => {
  const missingModule = { ...VALID, modules: ["intel"], tools: ["match_intel", "rank_exposures"] };
  assert.ok(validateConfigClient(missingModule, TOOLS).some((e) => e.includes("needs the exposure module")));
  const unknown = { ...VALID, tools: ["match_intel", "delete_everything"] };
  assert.ok(validateConfigClient(unknown, TOOLS).some((e) => e.includes("unknown tool")));
});

test("identity and step limits are checked", () => {
  const bad = { ...VALID, id: "has spaces!", name: "", max_steps: 99 };
  const errors = validateConfigClient(bad, TOOLS);
  assert.equal(errors.length, 3);
});

test("formatting helpers", () => {
  assert.equal(formatScore(54.6), "54.6");
  assert.equal(formatScore(36), "36");
  assert.equal(formatScore(42.24), "42.24");
  assert.equal(shortHash("abcdef1234567890", 6), "abcdef...");
  assert.deepEqual(stepCounts([{ status: "ok" }, { status: "pending" }, { status: "ok" }]), {
    ok: 2,
    pending: 1,
    skipped: 0,
    denied: 0,
  });
});

test("cloneConfig copies lists", () => {
  const copy = cloneConfig(VALID);
  copy.tools.push("assemble_briefing");
  copy.modules.push("risk");
  assert.deepEqual(VALID.tools, ["match_intel", "rank_exposures", "publish_package"]);
  assert.deepEqual(VALID.modules, ["intel", "exposure"]);
});
