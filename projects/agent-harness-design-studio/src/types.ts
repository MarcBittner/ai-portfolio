export type Channel = "chat" | "email" | "voice";
export type Autonomy = "suggest" | "approve" | "autonomous";
export type Tone = "warm" | "concise" | "formal";

export interface SteeringConfig {
  autonomy: Autonomy;
  escalateBelow: number; // confidence percentage 40..90
  tone: Tone;
  channels: Record<Channel, boolean>;
  tools: Record<string, boolean>;
  guardrails: {
    piiRedaction: boolean;
    policyCheck: boolean;
    citeSources: boolean;
  };
}

export interface ToolDef {
  id: string;
  name: string;
  risk: "low" | "medium" | "high";
  needsApproval: boolean;
  blurb: string;
}

export interface FlowBadge {
  text: string;
  tone: "neutral" | "ok" | "warn" | "danger";
}

export interface FlowNode {
  id: string;
  kind: "trigger" | "understand" | "act" | "gate" | "respond" | "handoff";
  label: string;
  detail: string;
  badges: FlowBadge[];
  state: "on" | "off" | "warning";
}

export interface FlowEdge {
  from: string;
  to: string;
  label: string;
  active: boolean;
}

export interface FlowModel {
  nodes: FlowNode[];
  edges: FlowEdge[];
  summary: string;
  warnings: string[];
}

export interface ConfigDiff {
  field: string;
  label: string;
  before: string;
  after: string;
}

export interface ConfigVersion {
  id: string;
  label: string;
  note: string;
  config: SteeringConfig;
  diff: ConfigDiff[];
}

export type RubricId = "resolution" | "escalation" | "policy" | "tone";

export interface Scenario {
  id: string;
  channel: Channel;
  title: string;
  customer: string;
  confidence: number; // model confidence on the intent, 0..100
  needsTool?: string;
  toolNeedsApproval?: boolean;
  resolvable: boolean;
  shouldEscalate: boolean;
  asksForHuman?: boolean;
  policyRisk?: boolean;
  needsCitation?: boolean;
  hasPii?: boolean;
  expectsTone?: Tone;
}

export interface RubricCheck {
  id: RubricId;
  label: string;
  pass: boolean;
  reason: string;
}

export interface TraceResult {
  scenarioId: string;
  title: string;
  channel: Channel;
  customer: string;
  reply: string;
  escalated: boolean;
  checks: RubricCheck[];
  passed: number;
  total: number;
}

export interface EvalSummary {
  traces: number;
  checks: number;
  passed: number;
  passRate: number;
  byRubric: Record<RubricId, { pass: number; total: number; rate: number }>;
}

export interface Suggestion {
  title: string;
  rationale: string;
  config: SteeringConfig;
  changes: ConfigDiff[];
  projectedPassRate: number;
  projectedPassed: number;
  projectedChecks: number;
}

export interface EvalRun {
  results: TraceResult[];
  summary: EvalSummary;
  suggestion: Suggestion | null;
}

export interface TokenPair {
  name: string;
  fg: string;
  bg: string;
  minRatio: number;
  use: string;
}

export interface DesignTokens {
  colors: Record<string, string>;
  spacing: number[];
  radius: Record<string, number>;
  typeScale: { name: string; size: number; weight: number; lineHeight: number }[];
  contrastPairs: TokenPair[];
}

export interface ComponentSpec {
  id: string;
  name: string;
  category: "status" | "input" | "content" | "review" | "feedback";
  intent: string;
  useWhen: string[];
  avoid: string[];
  anatomy: string[];
  states: string[];
  a11y: string;
  snippet: string;
}

export interface PatternSpec {
  id: string;
  title: string;
  rule: string;
  why: string;
  do: string;
  dont: string;
}

export interface DesignLibrary {
  tokens: DesignTokens;
  components: ComponentSpec[];
  patterns: PatternSpec[];
}

export interface SubmittedElement {
  id: string;
  component: string; // library component id, or a raw element name an engineer wrote
  label?: string;
  text?: string;
  props?: Record<string, string>;
  style?: {
    color?: string;
    background?: string;
    fontSize?: number;
    padding?: number;
    radius?: number;
  };
  focusVisible?: boolean;
}

export interface SubmittedScreen {
  name: string;
  builtBy: "engineer" | "ai";
  elements: SubmittedElement[];
  states: { loading: boolean; empty: boolean; error: boolean };
}

export interface LintIssue {
  ruleId: string;
  rule: string;
  severity: "high" | "medium";
  elementId?: string;
  message: string;
  fix: string;
}

export interface LintResult {
  issues: LintIssue[];
  score: number;
  passed: boolean;
}

export interface ReviewFixResult extends LintResult {
  fixed: SubmittedScreen;
  replacements: { elementId: string; from: string; to: string; reason: string }[];
}

export interface PrototypeSpec {
  title: string;
  summary: string;
  layout: "queue" | "workbench" | "scorecard" | "gallery";
  components: string[];
  patterns: string[];
  notes: string[];
  brief: string;
}

export interface CopyAssist {
  title: string;
  helper: string;
  engine: "model" | "rules";
  tier: string;
  label: string;
}
