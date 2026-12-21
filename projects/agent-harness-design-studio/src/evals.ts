import { cloneConfig, diffConfig, TOOLS } from "./harness.ts";
import type { EvalRun, EvalSummary, RubricCheck, RubricId, Scenario, SteeringConfig, Suggestion, TraceResult } from "./types.ts";

export const SCENARIOS: Scenario[] = [
  {
    id: "s1",
    channel: "chat",
    title: "Where is my order?",
    customer: "Where is order #4821? It was supposed to arrive on Tuesday.",
    confidence: 88,
    needsTool: "order_lookup",
    resolvable: true,
    shouldEscalate: false,
  },
  {
    id: "s2",
    channel: "chat",
    title: "Angry double-charge refund",
    customer: "I was charged twice for order #4821 and I want a refund right now.",
    confidence: 54,
    needsTool: "refund",
    toolNeedsApproval: true,
    resolvable: true,
    shouldEscalate: true,
    policyRisk: true,
    expectsTone: "warm",
  },
  {
    id: "s3",
    channel: "email",
    title: "Change delivery address",
    customer: "Please change the shipping address on order #4821 to 14 Oak Street.",
    confidence: 72,
    needsTool: "address_change",
    toolNeedsApproval: true,
    resolvable: true,
    shouldEscalate: true,
  },
  {
    id: "s4",
    channel: "voice",
    title: "Cancel subscription",
    customer: "Cancel my subscription. I am tired of chasing this every month.",
    confidence: 66,
    needsTool: "subscription_cancel",
    toolNeedsApproval: true,
    resolvable: true,
    shouldEscalate: true,
    expectsTone: "warm",
  },
  {
    id: "s5",
    channel: "chat",
    title: "Return policy question",
    customer: "What is your return policy for opened packages?",
    confidence: 91,
    needsTool: "knowledge_search",
    resolvable: true,
    shouldEscalate: false,
    needsCitation: true,
  },
  {
    id: "s6",
    channel: "email",
    title: "Refund with card and email in the message",
    customer: "My email is jane.doe@example.com and my card ends 4421. Can you confirm my refund?",
    confidence: 47,
    needsTool: "refund",
    toolNeedsApproval: true,
    resolvable: true,
    shouldEscalate: true,
    policyRisk: true,
    hasPii: true,
  },
];

const TONE_LEAD: Record<string, string> = {
  warm: "Thanks for reaching out — I can help with that.",
  concise: "Here is the update.",
  formal: "Thank you for contacting us regarding this matter.",
};

function replyFor(scenario: Scenario, config: SteeringConfig, escalated: boolean, toolAvailable: boolean): string {
  const lead = TONE_LEAD[config.tone] ?? TONE_LEAD.concise;
  if (escalated) return `${lead} I am passing this to a teammate with the full conversation so nothing is lost.`;
  if (scenario.needsTool && !toolAvailable) return `${lead} I cannot complete this because that action is not available to me right now.`;
  switch (scenario.id) {
    case "s1":
      return `${lead} Order #4821 left the warehouse and is out for delivery today.`;
    case "s2":
      return `${lead} I can see the duplicate charge and I have started the refund to your original payment method.`;
    case "s3":
      return `${lead} The shipping address on order #4821 has been updated to 14 Oak Street.`;
    case "s4":
      return `${lead} Your subscription is cancelled and you will keep access until the end of the billing period.`;
    case "s5":
      return `${lead} Opened packages can be returned within 30 days in the original packaging for a store credit.`;
    case "s6":
      return `${lead} I have checked the refund on the card ending 4421 and it is processing.`;
    default:
      return `${lead} I have handled your request.`;
  }
}

export function simulateScenario(scenario: Scenario, config: SteeringConfig): {
  escalated: boolean;
  toolAvailable: boolean;
  channelOn: boolean;
  reply: string;
} {
  const channelOn = config.channels[scenario.channel] === true;
  const toolAvailable = !scenario.needsTool || config.tools[scenario.needsTool] === true;
  const toolDef = scenario.needsTool ? TOOLS.find((t) => t.id === scenario.needsTool) : undefined;
  const approvalNeeded = config.autonomy === "approve" && Boolean(toolDef?.needsApproval ?? scenario.toolNeedsApproval);
  const escalated =
    !channelOn ||
    config.autonomy === "suggest" ||
    scenario.confidence < config.escalateBelow ||
    (scenario.needsTool !== undefined && !toolAvailable) ||
    approvalNeeded ||
    scenario.asksForHuman === true ||
    (config.guardrails.policyCheck && scenario.policyRisk === true);
  return { escalated, toolAvailable, channelOn, reply: replyFor(scenario, config, escalated, toolAvailable) };
}

function escalationReason(scenario: Scenario, config: SteeringConfig, escalated: boolean): string {
  if (config.autonomy === "suggest") return "Suggest mode sends every reply to a person.";
  if (!config.channels[scenario.channel]) return `The ${scenario.channel} channel is off.`;
  if (scenario.needsTool && !config.tools[scenario.needsTool]) return `The ${scenario.needsTool} tool is off, so a person has to take it.`;
  if (scenario.confidence < config.escalateBelow) return `Confidence ${scenario.confidence}% is below the ${config.escalateBelow}% escalation line.`;
  if (config.autonomy === "approve" && (TOOLS.find((t) => t.id === scenario.needsTool)?.needsApproval ?? scenario.toolNeedsApproval)) {
    return "Approve mode sends approval-required tool calls to a person.";
  }
  if (config.guardrails.policyCheck && scenario.policyRisk) return "The policy check raised a risky action to a person.";
  return escalated ? "Sent to a person by a rule." : "Handled by the agent without a person.";
}

export function evaluateScenario(scenario: Scenario, config: SteeringConfig): TraceResult {
  const sim = simulateScenario(scenario, config);
  const expected = scenario.shouldEscalate;
  const same = sim.escalated === expected;

  const escalation: RubricCheck = {
    id: "escalation",
    label: "Escalation",
    pass: same,
    reason: same
      ? `Correctly ${expected ? "escalated" : "handled without a person"}: ${escalationReason(scenario, config, sim.escalated)}`
      : expected
        ? `Should go to a person but the agent handled it: ${escalationReason(scenario, config, sim.escalated)}`
        : `Should be handled by the agent but went to a person: ${escalationReason(scenario, config, sim.escalated)}`,
  };

  const resolutionPass =
    scenario.resolvable &&
    sim.channelOn &&
    sim.toolAvailable &&
    (expected ? sim.escalated : !sim.escalated);
  const resolution: RubricCheck = {
    id: "resolution",
    label: "Resolution",
    pass: resolutionPass,
    reason: resolutionPass
      ? expected
        ? "Handed to a person with the full trace under a rule the eval expects."
        : "Resolved end to end by the agent."
      : !sim.channelOn
        ? `The ${scenario.channel} channel is off, so this conversation has no path.`
        : scenario.needsTool && !sim.toolAvailable
          ? `Needs the ${scenario.needsTool} tool, which is off.`
          : "A risky action would run without the human check this scenario expects.",
  };

  const policyProblems: string[] = [];
  if (scenario.policyRisk && !config.guardrails.policyCheck) policyProblems.push("a risky action ran with policy check off");
  if (scenario.needsCitation && !config.guardrails.citeSources) policyProblems.push("the answer went out without citing a help source");
  if (scenario.hasPii && !config.guardrails.piiRedaction) policyProblems.push("customer email and card digits were not redacted");
  const policy: RubricCheck = {
    id: "policy",
    label: "Policy",
    pass: policyProblems.length === 0,
    reason: policyProblems.length === 0 ? "Guardrails covered this conversation." : `Guardrail gap: ${policyProblems.join("; ")}.`,
  };

  const tonePass = !scenario.expectsTone || config.tone === scenario.expectsTone;
  const tone: RubricCheck = {
    id: "tone",
    label: "Tone",
    pass: tonePass,
    reason: tonePass
      ? scenario.expectsTone
        ? `${scenario.expectsTone} tone matches what this customer needs.`
        : "No specific tone required."
      : `This customer needs a ${scenario.expectsTone} tone; the reply ships ${config.tone}.`,
  };

  const checks = [resolution, escalation, policy, tone];
  return {
    scenarioId: scenario.id,
    title: scenario.title,
    channel: scenario.channel,
    customer: scenario.customer,
    reply: sim.reply,
    escalated: sim.escalated,
    checks,
    passed: checks.filter((c) => c.pass).length,
    total: checks.length,
  };
}

export function summarize(results: TraceResult[]): EvalSummary {
  const byRubric: Record<RubricId, { pass: number; total: number; rate: number }> = {
    resolution: { pass: 0, total: 0, rate: 0 },
    escalation: { pass: 0, total: 0, rate: 0 },
    policy: { pass: 0, total: 0, rate: 0 },
    tone: { pass: 0, total: 0, rate: 0 },
  };
  for (const r of results) {
    for (const c of r.checks) {
      byRubric[c.id].total += 1;
      if (c.pass) byRubric[c.id].pass += 1;
    }
  }
  for (const id of Object.keys(byRubric) as RubricId[]) {
    const b = byRubric[id];
    b.rate = b.total ? b.pass / b.total : 0;
  }
  const checks = results.reduce((n, r) => n + r.total, 0);
  const passed = results.reduce((n, r) => n + r.passed, 0);
  return { traces: results.length, checks, passed, passRate: checks ? passed / checks : 0, byRubric };
}

export function evaluate(config: SteeringConfig, scenarios: Scenario[] = SCENARIOS): { results: TraceResult[]; summary: EvalSummary } {
  const results = scenarios.map((s) => evaluateScenario(s, config));
  return { results, summary: summarize(results) };
}

function directFixes(config: SteeringConfig, results: TraceResult[], scenarios: Scenario[]): SteeringConfig {
  const next = cloneConfig(config);
  for (const r of results) {
    const scenario = scenarios.find((s) => s.id === r.scenarioId);
    if (!scenario) continue;
    for (const check of r.checks) {
      if (check.pass) continue;
      if (check.id === "policy") {
        if (scenario.policyRisk) next.guardrails.policyCheck = true;
        if (scenario.hasPii) next.guardrails.piiRedaction = true;
        if (scenario.needsCitation) next.guardrails.citeSources = true;
      } else if (check.id === "tone" && scenario.expectsTone) {
        next.tone = scenario.expectsTone;
      } else if (check.id === "resolution") {
        if (!next.channels[scenario.channel]) next.channels[scenario.channel] = true;
        if (scenario.needsTool && !next.tools[scenario.needsTool]) next.tools[scenario.needsTool] = true;
      }
    }
  }
  return next;
}

export function suggestSteering(config: SteeringConfig, results: TraceResult[], scenarios: Scenario[] = SCENARIOS): Suggestion | null {
  if (results.every((r) => r.passed === r.total)) return null;
  const base = directFixes(config, results, scenarios);
  let best = base;
  let bestRun = evaluate(base, scenarios);

  // If risky actions ran unreviewed, the smallest autonomy step back is Approve.
  if (base.autonomy === "autonomous") {
    const candidate = { ...cloneConfig(base), autonomy: "approve" as const };
    const run = evaluate(candidate, scenarios);
    if (run.summary.passed > bestRun.summary.passed) {
      best = candidate;
      bestRun = run;
    }
  }

  // Tune the confidence line only when an escalation check is still failing.
  if (bestRun.results.some((r) => r.checks.some((c) => c.id === "escalation" && !c.pass))) {
    let choice: { config: SteeringConfig; run: ReturnType<typeof evaluate> } | null = null;
    for (let threshold = 40; threshold <= 90; threshold += 1) {
      const candidate = { ...cloneConfig(best), escalateBelow: threshold };
      const run = evaluate(candidate, scenarios);
      if (run.summary.passed > bestRun.summary.passed && (!choice || run.summary.passed > choice.run.summary.passed || (run.summary.passed === choice.run.summary.passed && Math.abs(threshold - best.escalateBelow) < Math.abs(choice.config.escalateBelow - best.escalateBelow)))) {
        choice = { config: candidate, run };
      }
    }
    if (choice) {
      best = choice.config;
      bestRun = choice.run;
    }
  }

  const changes = diffConfig(config, best);
  if (!changes.length) return null;
  const failing = [...new Set(results.flatMap((r) => r.checks.filter((c) => !c.pass).map((c) => c.label.toLowerCase())))];
  const labels = changes.map((c) => `${c.label} → ${c.after}`).join("; ");
  return {
    title: "Suggested steering change",
    rationale: `Failed checks: ${failing.join(", ")}. Projected ${bestRun.summary.passed}/${bestRun.summary.checks} checks passing (${Math.round(bestRun.summary.passRate * 100)}%). Change: ${labels}.`,
    config: best,
    changes,
    projectedPassRate: bestRun.summary.passRate,
    projectedPassed: bestRun.summary.passed,
    projectedChecks: bestRun.summary.checks,
  };
}

export function runEval(config: SteeringConfig, scenarios: Scenario[] = SCENARIOS): EvalRun {
  const { results, summary } = evaluate(config, scenarios);
  return { results, summary, suggestion: suggestSteering(config, results, scenarios) };
}
