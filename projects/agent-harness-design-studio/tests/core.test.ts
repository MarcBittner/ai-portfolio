import assert from "node:assert/strict";
import { test } from "node:test";
import { cloneConfig, DEFAULT_CONFIG, diffConfig, flowFor, normalizeConfig } from "../src/harness.ts";
import { evaluate, runEval, SCENARIOS, simulateScenario, suggestSteering } from "../src/evals.ts";
import { COMPONENTS, contrastRatio, lintScreen, PATTERNS, reviewAndFix, SAMPLE_SUBMISSION, TOKENS } from "../src/library.ts";
import { assistCopy, composePrototype, SAMPLE_BRIEFS, type Chat } from "../src/prototype.ts";

test("flow reflects autonomy, threshold, channels and guardrails", () => {
  const base = flowFor(DEFAULT_CONFIG);
  assert.equal(base.nodes.length, 6);
  assert.match(base.summary, /escalates below 60%/);
  const auto = flowFor({ ...cloneConfig(DEFAULT_CONFIG), autonomy: "autonomous" });
  const gate = auto.nodes.find((n) => n.id === "gate")!;
  assert.equal(gate.state, "warning");
  assert.ok(auto.warnings.some((w) => /skips human approval/i.test(w)));
  const noChannel = flowFor({ ...cloneConfig(DEFAULT_CONFIG), channels: { chat: false, email: false, voice: false } });
  assert.ok(noChannel.warnings.some((w) => /no channel/i.test(w)));
  assert.ok(!noChannel.edges.find((e) => e.from === "trigger")!.active);
});

test("config diff and normalization", () => {
  const next = { ...cloneConfig(DEFAULT_CONFIG), escalateBelow: 50, guardrails: { ...DEFAULT_CONFIG.guardrails, policyCheck: true } };
  const diffs = diffConfig(DEFAULT_CONFIG, next);
  assert.deepEqual(diffs.map((d) => d.field).sort(), ["escalateBelow", "guardrails.policyCheck"]);
  assert.equal(diffs.find((d) => d.field === "escalateBelow")!.after, "50%");
  assert.equal(normalizeConfig({ escalateBelow: 500 }).escalateBelow, 90);
  assert.equal(normalizeConfig({ autonomy: "bogus" as never }).autonomy, DEFAULT_CONFIG.autonomy);
});

test("default steering passes most checks but fails policy and tone", () => {
  const run = runEval(DEFAULT_CONFIG);
  assert.equal(run.summary.checks, SCENARIOS.length * 4);
  assert.ok(run.summary.passed > 0 && run.summary.passed < run.summary.checks);
  const s2 = run.results.find((r) => r.scenarioId === "s2")!;
  assert.equal(s2.checks.find((c) => c.id === "policy")!.pass, false);
  assert.equal(s2.checks.find((c) => c.id === "tone")!.pass, false);
  assert.ok(run.suggestion);
});

test("suggested steering change improves the eval and leaves no failure", () => {
  const run = runEval(DEFAULT_CONFIG);
  assert.ok(run.suggestion);
  const after = evaluate(run.suggestion.config);
  assert.ok(after.summary.passed > run.summary.passed);
  assert.equal(after.summary.passRate, 1);
  assert.equal(suggestSteering(run.suggestion.config, after.results), null);
  const fields = run.suggestion.changes.map((c) => c.field);
  assert.ok(fields.includes("guardrails.policyCheck"));
  assert.ok(fields.includes("tone"));
  assert.ok(fields.includes("tools.subscription_cancel"));
});

test("autonomous mode lets an approval-required action run and evals catch it", () => {
  const auto = { ...cloneConfig(DEFAULT_CONFIG), autonomy: "autonomous" as const };
  const s3 = evaluate(auto).results.find((r) => r.scenarioId === "s3")!;
  assert.equal(s3.escalated, false);
  assert.equal(s3.checks.find((c) => c.id === "escalation")!.pass, false);
  assert.equal(s3.checks.find((c) => c.id === "resolution")!.pass, false);
  const run = runEval(auto);
  assert.ok(run.suggestion);
  assert.equal(run.suggestion.config.autonomy, "approve");
  assert.ok(evaluate(run.suggestion.config).summary.passed > run.summary.passed);
});

test("turning off guardrails creates named policy failures", () => {
  const off = { ...cloneConfig(DEFAULT_CONFIG), guardrails: { piiRedaction: false, policyCheck: false, citeSources: false } };
  const run = evaluate(off);
  const s5 = run.results.find((r) => r.scenarioId === "s5")!;
  assert.match(s5.checks.find((c) => c.id === "policy")!.reason, /citing/i);
  const s6 = run.results.find((r) => r.scenarioId === "s6")!;
  assert.match(s6.checks.find((c) => c.id === "policy")!.reason, /redacted/i);
});

test("simulation is deterministic per scenario and config", () => {
  const a = simulateScenario(SCENARIOS[0], DEFAULT_CONFIG);
  const b = simulateScenario(SCENARIOS[0], DEFAULT_CONFIG);
  assert.deepEqual(a, b);
  const other = simulateScenario(SCENARIOS[0], { ...cloneConfig(DEFAULT_CONFIG), autonomy: "suggest" });
  assert.equal(other.escalated, true);
});

test("every token pair clears its contrast floor", () => {
  for (const pair of TOKENS.contrastPairs) {
    const ratio = contrastRatio(TOKENS.colors[pair.fg], TOKENS.colors[pair.bg]);
    assert.ok(ratio >= pair.minRatio, `${pair.name}: ${ratio.toFixed(2)} < ${pair.minRatio}`);
  }
});

test("design library has unique components and patterns", () => {
  assert.equal(new Set(COMPONENTS.map((c) => c.id)).size, COMPONENTS.length);
  assert.equal(new Set(PATTERNS.map((p) => p.id)).size, PATTERNS.length);
  for (const c of COMPONENTS) assert.ok(c.a11y.length > 10 && c.useWhen.length > 0 && c.snippet.length > 0);
});

test("screen review catches each rule in the AI-built sample", () => {
  const lint = lintScreen(SAMPLE_SUBMISSION);
  const rules = new Set(lint.issues.map((i) => i.ruleId));
  for (const id of ["non-library-component", "off-token-color", "off-token-scale", "low-contrast", "missing-focus", "color-only-status", "missing-screen-state"]) {
    assert.ok(rules.has(id), `expected issue ${id}`);
  }
  assert.ok(lint.score < 50);
  assert.equal(lint.passed, false);
});

test("library fix clears every rule and reaches 100", () => {
  const result = reviewAndFix(SAMPLE_SUBMISSION);
  assert.equal(result.passed, true);
  assert.equal(result.score, 100);
  assert.equal(lintScreen(result.fixed).issues.length, 0);
  assert.ok(result.replacements.length >= 8);
  const status = result.fixed.elements.find((e) => e.id === "e4")!;
  assert.equal(status.component, "status-pill");
  assert.ok(status.label && status.label.length > 0);
});

test("clean screen passes with no issues", () => {
  const clean = { name: "ok", builtBy: "engineer" as const, elements: [{ id: "a", component: "button", label: "Run eval", style: { color: TOKENS.colors.ink, background: TOKENS.colors.surface, fontSize: 14, padding: 16, radius: 10 }, focusVisible: true }], states: { loading: true, empty: true, error: true } };
  assert.equal(lintScreen(clean).passed, true);
});

test("prototype composer only emits library components and known patterns", () => {
  const ids = new Set(COMPONENTS.map((c) => c.id));
  const pids = new Set(PATTERNS.map((p) => p.id));
  for (const s of [...SAMPLE_BRIEFS, { label: "unknown", brief: "make something nice" }]) {
    const spec = composePrototype(s.brief);
    assert.ok(spec.components.length > 0);
    assert.ok(spec.components.every((c) => ids.has(c)), `${s.label}: ${spec.components}`);
    assert.ok(spec.patterns.every((p) => pids.has(p)));
    assert.ok(spec.title.length > 2 && spec.summary.length > 20);
  }
  const esc = composePrototype("escalation review queue with a confidence threshold and an eval scorecard");
  assert.ok(esc.components.includes("status-pill") && esc.components.includes("eval-score-card"));
  assert.equal(esc.layout, "queue");
});

test("copy assist falls back to rules without a model and labels it honestly", async () => {
  const copy = await assistCopy("Prototype an escalation queue", undefined, "test");
  assert.equal(copy.engine, "rules");
  assert.equal(copy.tier, "offline");
  assert.match(copy.title, /Escalation/i);
});

test("copy assist accepts valid model copy and rejects invented numbers", async () => {
  const good: Chat = async () => ({ text: "TITLE: Escalation queue\nHELPER: Review low-confidence conversations and override replies.", tier: "free", label: "gemma" });
  const ok = await assistCopy("Escalation queue brief", good, "test");
  assert.equal(ok.engine, "model");
  assert.equal(ok.title, "Escalation queue");
  assert.equal(ok.label, "gemma");

  const bad: Chat = async () => ({ text: "TITLE: Cut cost 42%\nHELPER: Review low-confidence conversations in 5 minutes.", tier: "fallback", label: "qwen" });
  const rejected = await assistCopy("Escalation queue brief", bad, "test");
  assert.equal(rejected.engine, "rules");
  assert.ok(!rejected.helper.includes("42%"));
});
