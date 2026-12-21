import type { ReactNode } from "react";
import type { ConfigDiff, EvalSummary, FlowBadge, FlowNode, PatternSpec, RubricCheck } from "../src/types.ts";

type PillTone = "ok" | "warn" | "danger" | "neutral";

const PILL_ICON: Record<PillTone, string> = { ok: "✓", warn: "!", danger: "✕", neutral: "•" };

export function StatusPill({ tone = "neutral", children }: { tone?: PillTone; children: ReactNode }) {
  return (
    <span className={`pill pill-${tone}`}>
      <span aria-hidden="true">{PILL_ICON[tone]}</span>
      <span>{children}</span>
    </span>
  );
}

export function Button({
  children, onClick, variant = "secondary", disabled, type = "button", ariaPressed,
}: {
  children: ReactNode;
  onClick?: () => void;
  variant?: "primary" | "secondary" | "ghost";
  disabled?: boolean;
  type?: "button" | "submit";
  ariaPressed?: boolean;
}) {
  return (
    <button type={type} className={`btn btn-${variant}`} onClick={onClick} disabled={disabled} aria-pressed={ariaPressed}>
      {children}
    </button>
  );
}

export function ChannelChip({ channel }: { channel: string }) {
  return <span className="chip">{channel}</span>;
}

export function ConversationBubble({
  speaker, channel, confidence, escalated, children,
}: {
  speaker: "customer" | "agent";
  channel?: string;
  confidence?: number;
  escalated?: boolean;
  children: ReactNode;
}) {
  return (
    <div className={`bubble bubble-${speaker}${escalated ? " bubble-escalated" : ""}`}>
      <div className="bubble-meta">
        <span className="bubble-speaker">{speaker === "customer" ? "Customer" : "Agent reply"}</span>
        {channel ? <ChannelChip channel={channel} /> : null}
        {confidence !== undefined ? <span className="meta-num">confidence {confidence}%</span> : null}
        {escalated ? <StatusPill tone="warn">Escalated</StatusPill> : null}
      </div>
      <p className="bubble-text">{children}</p>
    </div>
  );
}

export function TraceStep({ n, label, detail, tone }: { n: number; label: string; detail: string; tone?: PillTone }) {
  return (
    <li className="trace-step">
      <span className="trace-n" aria-hidden="true">{n}</span>
      <div className="trace-body">
        <div className="trace-head">
          <strong>{label}</strong>
          {tone ? <StatusPill tone={tone}>{tone === "ok" ? "Done" : tone === "warn" ? "Gated" : tone === "danger" ? "Blocked" : "Step"}</StatusPill> : null}
        </div>
        <span className="trace-detail">{detail}</span>
      </div>
    </li>
  );
}

export function SteeringControl({
  label, value, hint, children, changed, warning,
}: {
  label: string;
  value: string;
  hint?: string;
  children: ReactNode;
  changed?: boolean;
  warning?: boolean;
}) {
  return (
    <div className={`steer-control${changed ? " steer-changed" : ""}${warning ? " steer-warning" : ""}`}>
      <div className="steer-head">
        <label className="steer-label">{label}</label>
        <span className="steer-value">{value}</span>
      </div>
      {children}
      {hint ? <p className="steer-hint">{hint}</p> : null}
    </div>
  );
}

export function EvalScoreCard({ check }: { check: RubricCheck }) {
  return (
    <div className={`score-card ${check.pass ? "score-pass" : "score-fail"}`}>
      <div className="score-card-head">
        <strong>{check.label}</strong>
        <StatusPill tone={check.pass ? "ok" : "danger"}>{check.pass ? "Pass" : "Fail"}</StatusPill>
      </div>
      <p>{check.reason}</p>
    </div>
  );
}

export function ScoreMeter({
  label, rate, passed, total,
}: {
  label: string;
  rate: number;
  passed: number;
  total: number;
}) {
  const pct = Math.round(rate * 100);
  const tone = rate >= 0.95 ? "ok" : rate >= 0.75 ? "warn" : "danger";
  return (
    <div className="meter">
      <div className="meter-head">
        <span className="meter-label">{label}</span>
        <span className="meter-num">{pct}%</span>
      </div>
      <div className="meter-track" role="img" aria-label={`${label}: ${pct}% (${passed} of ${total})`}>
        <div className={`meter-fill meter-${tone}`} style={{ width: `${Math.max(2, pct)}%` }} />
      </div>
      <span className="meter-sub">{passed} of {total} checks</span>
    </div>
  );
}

export function RubricSummary({ summary }: { summary: EvalSummary }) {
  const labels: { id: keyof typeof summary.byRubric; name: string }[] = [
    { id: "resolution", name: "Resolution" },
    { id: "escalation", name: "Escalation" },
    { id: "policy", name: "Policy" },
    { id: "tone", name: "Tone" },
  ];
  return (
    <div className="meter-grid">
      <ScoreMeter label="Overall pass rate" rate={summary.passRate} passed={summary.passed} total={summary.checks} />
      {labels.map((l) => (
        <ScoreMeter key={l.id} label={l.name} rate={summary.byRubric[l.id].rate} passed={summary.byRubric[l.id].pass} total={summary.byRubric[l.id].total} />
      ))}
    </div>
  );
}

export function RuleCard({
  title, severity, message, fix, tone,
}: {
  title: string;
  severity: string;
  message: string;
  fix?: string;
  tone?: "do" | "dont";
}) {
  return (
    <div className={`rule-card rule-${tone ?? (severity === "high" || severity === "medium" ? severity : "info")}`}>
      <div className="rule-head">
        <strong>{title}</strong>
        <StatusPill tone={tone === "do" ? "ok" : tone === "dont" ? "danger" : severity === "high" ? "danger" : "warn"}>{severity}</StatusPill>
      </div>
      <p>{message}</p>
      {fix ? <p className="rule-fix"><span>Fix:</span> {fix}</p> : null}
    </div>
  );
}

export function DiffList({ diffs }: { diffs: ConfigDiff[] }) {
  if (!diffs.length) return <p className="muted">No changes yet.</p>;
  return (
    <ul className="diff-list">
      {diffs.map((d) => (
        <li key={d.field}>
          <span className="diff-label">{d.label}</span>
          <span className="diff-before">{d.before}</span>
          <span aria-hidden="true" className="diff-arrow">→</span>
          <span className="diff-after">{d.after}</span>
        </li>
      ))}
    </ul>
  );
}

export function Callout({
  tone = "info", title, children, action,
}: {
  tone?: "info" | "ok" | "warn" | "danger";
  title?: string;
  children: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className={`callout callout-${tone}`} role={tone === "danger" || tone === "warn" ? "alert" : "status"}>
      <div className="callout-body">
        {title ? <strong className="callout-title">{title}</strong> : null}
        <div>{children}</div>
      </div>
      {action ? <div className="callout-action">{action}</div> : null}
    </div>
  );
}

export function EmptyState({ title, body, action }: { title: string; body: string; action?: ReactNode }) {
  return (
    <div className="empty-state">
      <h3>{title}</h3>
      <p>{body}</p>
      {action ? <div>{action}</div> : null}
    </div>
  );
}

export function FlowBadges({ badges }: { badges: FlowBadge[] }) {
  // Badge tones map onto the same text-carrying pills so meaning never depends on color alone.
  const toPill = (t: FlowBadge["tone"]): PillTone => (t === "ok" ? "ok" : t === "warn" ? "warn" : t === "danger" ? "danger" : "neutral");
  return (
    <div className="badge-row">
      {badges.map((b, i) => (
        <StatusPill key={`${b.text}-${i}`} tone={toPill(b.tone)}>{b.text}</StatusPill>
      ))}
    </div>
  );
}

export function FlowNodeView({ node, index }: { node: FlowNode; index: number }) {
  return (
    <div className={`flow-node flow-${node.state}`}>
      <div className="flow-node-top">
        <span className="flow-step">{index + 1}</span>
        <span className="flow-kind">{node.kind}</span>
      </div>
      <strong className="flow-label">{node.label}</strong>
      <p className="flow-detail">{node.detail}</p>
      <FlowBadges badges={node.badges} />
    </div>
  );
}

export function PatternCard({ pattern }: { pattern: PatternSpec }) {
  return (
    <div className="pattern-card">
      <h4>{pattern.title}</h4>
      <p className="pattern-rule">{pattern.rule}</p>
      <p className="muted">{pattern.why}</p>
      <div className="pattern-pair">
        <p><span className="mark ok">Do</span> {pattern.do}</p>
        <p><span className="mark bad">Avoid</span> {pattern.dont}</p>
      </div>
    </div>
  );
}

export function PrototypePreview({ components }: { components: string[] }) {
  return (
    <div className="proto-preview">
      {components.map((c) => (
        <div key={c} className="proto-block">
          <span className="proto-block-name">{c}</span>
          <ComponentPreview id={c} />
        </div>
      ))}
    </div>
  );
}

export function ComponentPreview({ id }: { id: string }) {
  switch (id) {
    case "status-pill":
      return (
        <div className="preview-row">
          <StatusPill tone="ok">Pass</StatusPill>
          <StatusPill tone="warn">Needs review</StatusPill>
          <StatusPill tone="danger">Fail</StatusPill>
          <StatusPill tone="neutral">Escalated</StatusPill>
        </div>
      );
    case "button":
      return (
        <div className="preview-row">
          <Button variant="primary">Run eval</Button>
          <Button variant="secondary">Save version</Button>
          <Button variant="ghost">Cancel</Button>
        </div>
      );
    case "conversation-bubble":
      return (
        <div className="preview-stack">
          <ConversationBubble speaker="customer" channel="chat">I was charged twice for order #4821.</ConversationBubble>
          <ConversationBubble speaker="agent" channel="chat" confidence={54} escalated>I am passing this to a teammate with the full conversation.</ConversationBubble>
        </div>
      );
    case "trace-step":
      return (
        <ol className="trace-list">
          <TraceStep n={1} label="Understood intent" detail="Confidence 54%, below the 60% escalation line." tone="ok" />
          <TraceStep n={2} label="Called refund" detail="Approval required before the tool runs." tone="warn" />
        </ol>
      );
    case "steering-control":
      return (
        <SteeringControl label="Escalate below" value="60%" hint="Low-confidence conversations go to a person." changed>
          <input type="range" min={40} max={90} defaultValue={60} aria-label="Escalate below confidence" />
        </SteeringControl>
      );
    case "eval-score-card":
      return (
        <EvalScoreCard
          check={{ id: "policy", label: "Policy", pass: false, reason: "Guardrail gap: a risky action ran with policy check off." }}
        />
      );
    case "score-meter":
      return <ScoreMeter label="Overall pass rate" rate={0.79} passed={19} total={24} />;
    case "rule-card":
      return (
        <RuleCard
          title="Use a library component"
          severity="high"
          message='"e2" uses "div.card", which is not in the shared design library.'
          fix="Replace with rule-card from the library."
        />
      );
    case "diff-list":
      return (
        <DiffList
          diffs={[
            { field: "tone", label: "Reply tone", before: "Concise", after: "Warm" },
            { field: "guardrails.policyCheck", label: "Policy check", before: "off", after: "on" },
          ]}
        />
      );
    case "callout":
      return (
        <Callout tone="warn" title="Conflict">
          Autonomous mode skips human approval for Refund and Address change, which the policy marks as needing a person.
        </Callout>
      );
    case "empty-state":
      return <EmptyState title="No runs yet" body="Run the eval to score this steering version." action={<Button variant="primary">Run eval</Button>} />;
    default:
      return <p className="muted">Unknown component: {id}</p>;
  }
}
