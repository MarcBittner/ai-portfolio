import type { Autonomy, Channel, ConfigDiff, FlowBadge, FlowModel, SteeringConfig, ToolDef, Tone } from "./types.ts";

export const CHANNELS: { id: Channel; name: string }[] = [
  { id: "chat", name: "Chat" },
  { id: "email", name: "Email" },
  { id: "voice", name: "Voice" },
];

export const TOOLS: ToolDef[] = [
  { id: "order_lookup", name: "Order lookup", risk: "low", needsApproval: false, blurb: "Read order status, delivery date and tracking." },
  { id: "address_change", name: "Address change", risk: "medium", needsApproval: true, blurb: "Change the shipping address before dispatch." },
  { id: "refund", name: "Refund", risk: "high", needsApproval: true, blurb: "Issue a full or partial refund to the original payment method." },
  { id: "subscription_cancel", name: "Cancel subscription", risk: "high", needsApproval: true, blurb: "Cancel a recurring plan and confirm the end date." },
  { id: "knowledge_search", name: "Knowledge search", risk: "low", needsApproval: false, blurb: "Search published help articles and policies." },
];

export const AUTONOMY: { id: Autonomy; name: string; detail: string }[] = [
  { id: "suggest", name: "Suggest", detail: "Agent drafts replies; a person sends every one." },
  { id: "approve", name: "Approve risky", detail: "Agent sends replies; low-confidence cases and risky tools go to a person." },
  { id: "autonomous", name: "Autonomous", detail: "Agent sends and acts within guardrails; policy still gates high-risk tools." },
];

export const TONES: { id: Tone; name: string; sample: string }[] = [
  { id: "warm", name: "Warm", sample: "Thanks for your patience — I can see exactly where your order is." },
  { id: "concise", name: "Concise", sample: "Order #4821 is out for delivery. Tracking: 1Z-884-PK." },
  { id: "formal", name: "Formal", sample: "Please be advised that order #4821 is currently out for delivery." },
];

export const DEFAULT_CONFIG: SteeringConfig = {
  autonomy: "approve",
  escalateBelow: 60,
  tone: "concise",
  channels: { chat: true, email: true, voice: true },
  tools: { order_lookup: true, address_change: true, refund: true, subscription_cancel: false, knowledge_search: true },
  guardrails: { piiRedaction: true, policyCheck: false, citeSources: true },
};

export function cloneConfig(c: SteeringConfig): SteeringConfig {
  return {
    autonomy: c.autonomy,
    escalateBelow: c.escalateBelow,
    tone: c.tone,
    channels: { ...c.channels },
    tools: { ...c.tools },
    guardrails: { ...c.guardrails },
  };
}

export function normalizeConfig(raw: Partial<SteeringConfig> | undefined): SteeringConfig {
  const c = cloneConfig(DEFAULT_CONFIG);
  if (!raw || typeof raw !== "object") return c;
  if (raw.autonomy === "suggest" || raw.autonomy === "approve" || raw.autonomy === "autonomous") c.autonomy = raw.autonomy;
  if (typeof raw.escalateBelow === "number" && Number.isFinite(raw.escalateBelow)) {
    c.escalateBelow = Math.min(90, Math.max(40, Math.round(raw.escalateBelow)));
  }
  if (raw.tone === "warm" || raw.tone === "concise" || raw.tone === "formal") c.tone = raw.tone;
  for (const ch of CHANNELS) {
    if (raw.channels && typeof raw.channels[ch.id] === "boolean") c.channels[ch.id] = raw.channels[ch.id]!;
  }
  for (const t of TOOLS) {
    if (raw.tools && typeof raw.tools[t.id] === "boolean") c.tools[t.id] = raw.tools[t.id]!;
  }
  if (raw.guardrails) {
    for (const k of ["piiRedaction", "policyCheck", "citeSources"] as const) {
      if (typeof raw.guardrails[k] === "boolean") c.guardrails[k] = raw.guardrails[k]!;
    }
  }
  return c;
}

export function enabledChannels(c: SteeringConfig): Channel[] {
  return CHANNELS.filter((ch) => c.channels[ch.id]).map((ch) => ch.id);
}

export function enabledTools(c: SteeringConfig): ToolDef[] {
  return TOOLS.filter((t) => c.tools[t.id]);
}

const toneName = (t: Tone) => TONES.find((x) => x.id === t)?.name ?? t;
const autonomyName = (a: Autonomy) => AUTONOMY.find((x) => x.id === a)?.name ?? a;

export function flowFor(config: SteeringConfig): FlowModel {
  const chans = enabledChannels(config);
  const tools = enabledTools(config);
  const warnings: string[] = [];
  const channelLabel = chans.length ? chans.map((c) => CHANNELS.find((x) => x.id === c)!.name).join(" · ") : "No channel";

  if (!chans.length) warnings.push("No channel is on, so the agent cannot receive a conversation.");
  if (!tools.length) warnings.push("No tools are on. The agent can answer questions but cannot look up or change an order.");
  if (!config.guardrails.piiRedaction) warnings.push("PII redaction is off. Customer emails and card digits will reach the model and the reply.");
  if (!config.guardrails.policyCheck) warnings.push("Policy check is off. Refunds and other risky actions run without a policy gate.");
  if (config.escalateBelow >= 80) warnings.push(`Escalation below ${config.escalateBelow}% sends most conversations to a person.`);
  if (config.escalateBelow <= 45) warnings.push(`Escalation below ${config.escalateBelow}% lets low-confidence answers ship without a person.`);
  const approvalTools = tools.filter((t) => t.needsApproval);
  if (config.autonomy === "autonomous" && approvalTools.length) {
    warnings.push(`Autonomous mode skips human approval for ${approvalTools.map((t) => t.name).join(", ")}, which the policy marks as needing a person.`);
  }
  const gateBadges: FlowBadge[] = [];
  let gateLabel = "";
  let gateDetail = "";
  let gateState: "on" | "warning" = "on";
  if (config.autonomy === "suggest") {
    gateLabel = "Human review on every reply";
    gateDetail = "The agent drafts; a person sends. Nothing reaches the customer unreviewed.";
    gateBadges.push({ text: "100% human review", tone: "neutral" });
  } else if (config.autonomy === "approve") {
    gateLabel = `Review when confidence < ${config.escalateBelow}%`;
    gateDetail = approvalTools.length
      ? `Plus human approval for: ${approvalTools.map((t) => t.name).join(", ")}.`
      : "No risky tools are on, so only the confidence gate routes to a person.";
    gateBadges.push({ text: `confidence < ${config.escalateBelow}%`, tone: "warn" });
    if (approvalTools.length) gateBadges.push({ text: "risky tools need approval", tone: "warn" });
  } else {
    gateLabel = `Autonomous above ${config.escalateBelow}% confidence`;
    gateDetail = approvalTools.length
      ? `Tools run without approval, including ${approvalTools.map((t) => t.name).join(", ")}. A policy check still hands off risky actions when it is on.`
      : "No risky tools are on; any guardrail failure still hands off.";
    gateBadges.push({ text: `confidence < ${config.escalateBelow}% hands off`, tone: "warn" });
    if (approvalTools.length) {
      gateState = "warning";
      gateBadges.push({ text: "runs approval tools without a person", tone: "danger" });
    }
  }

  const guardBadges: FlowBadge[] = [
    { text: config.guardrails.piiRedaction ? "PII redaction on" : "PII redaction off", tone: config.guardrails.piiRedaction ? "ok" : "danger" },
    { text: config.guardrails.policyCheck ? "Policy check on" : "Policy check off", tone: config.guardrails.policyCheck ? "ok" : "warn" },
    { text: config.guardrails.citeSources ? "Cite sources on" : "Cite sources off", tone: config.guardrails.citeSources ? "ok" : "warn" },
  ];

  const nodes: FlowModel["nodes"] = [
    {
      id: "trigger",
      kind: "trigger",
      label: "Customer message",
      detail: chans.length ? `Listens on ${channelLabel}.` : "No channel selected.",
      badges: chans.map((c) => ({ text: CHANNELS.find((x) => x.id === c)!.name, tone: "neutral" as const })),
      state: chans.length ? "on" : "warning",
    },
    {
      id: "understand",
      kind: "understand",
      label: "Understand intent",
      detail: `Reads the conversation and scores confidence. Reply tone: ${toneName(config.tone)}.`,
      badges: [{ text: `${toneName(config.tone)} tone`, tone: "neutral" }],
      state: "on",
    },
    {
      id: "act",
      kind: "act",
      label: "Act with tools",
      detail: tools.length ? `May call: ${tools.map((t) => t.name).join(", ")}.` : "No tools on.",
      badges: tools.slice(0, 4).map((t) => ({
        text: t.needsApproval ? `${t.name} · approval` : t.name,
        tone: t.needsApproval ? ("warn" as const) : ("ok" as const),
      })),
      state: tools.length ? "on" : "off",
    },
    {
      id: "gate",
      kind: "gate",
      label: "Steering gate",
      detail: gateDetail,
      badges: gateBadges,
      state: gateState,
    },
    {
      id: "respond",
      kind: "respond",
      label: "Respond",
      detail: `Sends the reply on ${chans.length ? channelLabel : "no channel"} in a ${config.tone} tone after guardrails pass.`,
      badges: guardBadges,
      state: "on",
    },
    {
      id: "handoff",
      kind: "handoff",
      label: "Human handoff",
      detail:
        config.autonomy === "suggest"
          ? "Every conversation lands here before sending."
          : `Low-confidence cases (below ${config.escalateBelow}%) and failed guardrails land here with the full trace.`,
      badges: [{ text: config.autonomy === "suggest" ? "all replies" : `confidence < ${config.escalateBelow}%`, tone: "warn" }],
      state: config.autonomy === "suggest" ? "on" : "on",
    },
  ];
  const edges: FlowModel["edges"] = [
    { from: "trigger", to: "understand", label: "new message", active: chans.length > 0 },
    { from: "understand", to: "act", label: "needs data", active: chans.length > 0 && tools.length > 0 },
    { from: "understand", to: "gate", label: "assess", active: chans.length > 0 },
    { from: "act", to: "gate", label: "result", active: chans.length > 0 },
    { from: "gate", to: "respond", label: "cleared", active: chans.length > 0 },
    { from: "gate", to: "handoff", label: "needs a person", active: true },
  ];
  const summary = `${autonomyName(config.autonomy)} · escalates below ${config.escalateBelow}% · ${toneLabel(config.tone)} tone · ${tools.length} of ${TOOLS.length} tools · ${config.guardrails.policyCheck ? "policy check on" : "policy check off"}`;
  return { nodes, edges, summary, warnings };
}

function toneLabel(t: Tone): string {
  return toneName(t).toLowerCase();
}

function fmtValue(v: unknown): string {
  if (typeof v === "boolean") return v ? "on" : "off";
  if (typeof v === "number") return `${v}%`;
  return String(v);
}

export function diffConfig(before: SteeringConfig, after: SteeringConfig): ConfigDiff[] {
  const diffs: ConfigDiff[] = [];
  const add = (field: string, label: string, a: unknown, b: unknown) => {
    if (a !== b) diffs.push({ field, label, before: fmtValue(a), after: fmtValue(b) });
  };
  add("autonomy", "Autonomy mode", autonomyName(before.autonomy), autonomyName(after.autonomy));
  add("escalateBelow", "Escalate below confidence", before.escalateBelow, after.escalateBelow);
  add("tone", "Reply tone", toneName(before.tone), toneName(after.tone));
  for (const ch of CHANNELS) add(`channels.${ch.id}`, `${ch.name} channel`, before.channels[ch.id], after.channels[ch.id]);
  for (const t of TOOLS) add(`tools.${t.id}`, `${t.name} tool`, before.tools[t.id], after.tools[t.id]);
  add("guardrails.piiRedaction", "PII redaction", before.guardrails.piiRedaction, after.guardrails.piiRedaction);
  add("guardrails.policyCheck", "Policy check", before.guardrails.policyCheck, after.guardrails.policyCheck);
  add("guardrails.citeSources", "Cite sources", before.guardrails.citeSources, after.guardrails.citeSources);
  return diffs;
}

export function applyFieldChange(config: SteeringConfig, field: string, value: unknown): SteeringConfig {
  const next = cloneConfig(config);
  if (field === "autonomy" && typeof value === "string") next.autonomy = value as Autonomy;
  else if (field === "tone" && typeof value === "string") next.tone = value as Tone;
  else if (field === "escalateBelow" && typeof value === "number") next.escalateBelow = Math.min(90, Math.max(40, Math.round(value)));
  else if (field.startsWith("channels.") && typeof value === "boolean") next.channels[field.slice(9) as Channel] = value;
  else if (field.startsWith("tools.") && typeof value === "boolean") next.tools[field.slice(6)] = value;
  else if (field.startsWith("guardrails.") && typeof value === "boolean") next.guardrails[field.slice(11) as "piiRedaction" | "policyCheck" | "citeSources"] = value;
  return next;
}
