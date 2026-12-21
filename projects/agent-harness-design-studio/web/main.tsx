import { useCallback, useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import { diffConfig } from "../src/harness.ts";
import { contrastRatio } from "../src/library.ts";
import type {
  Autonomy, Channel, ConfigVersion, CopyAssist, DesignLibrary, EvalRun, EvalSummary, FlowModel, LintResult, PrototypeSpec,
  ReviewFixResult, Scenario, SteeringConfig, SubmittedScreen, Tone, ToolDef,
} from "../src/types.ts";
import {
  Button, Callout, ChannelChip, ComponentPreview, ConversationBubble, DiffList, EmptyState, EvalScoreCard, FlowNodeView, PatternCard,
  PrototypePreview, RuleCard, RubricSummary, ScoreMeter, StatusPill, SteeringControl, TraceStep,
} from "./ui.tsx";

interface Bootstrap {
  config: SteeringConfig;
  tools: ToolDef[];
  channels: { id: Channel; name: string }[];
  autonomy: { id: Autonomy; name: string; detail: string }[];
  tones: { id: Tone; name: string; sample: string }[];
  scenarios: Scenario[];
  library: DesignLibrary;
  sampleBriefs: { label: string; brief: string }[];
  sampleSubmission: SubmittedScreen;
  modelConfigured: boolean;
}

type TabId = "harness" | "eval" | "library" | "prototype";
type Decision = "pending" | "pass" | "fail";

const TABS: { id: TabId; n: number; name: string; hint: string }[] = [
  { id: "harness", n: 1, name: "Configure & steer", hint: "Shape the agent and see the flow change" },
  { id: "eval", n: 2, name: "Evaluate", hint: "Score traces, review and apply the fix" },
  { id: "library", n: 3, name: "Design library", hint: "Tokens, live components and patterns" },
  { id: "prototype", n: 4, name: "Prototype & review", hint: "Compose a prototype, review AI-built UI" },
];

async function api<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, body === undefined ? undefined : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  if (!res.ok) throw new Error(`${path} answered ${res.status}`);
  return (await res.json()) as T;
}

const clone = (c: SteeringConfig): SteeringConfig => JSON.parse(JSON.stringify(c)) as SteeringConfig;

function setPath(config: SteeringConfig, field: string, value: unknown): SteeringConfig {
  const next = clone(config);
  if (field === "autonomy") next.autonomy = value as Autonomy;
  else if (field === "tone") next.tone = value as Tone;
  else if (field === "escalateBelow") next.escalateBelow = Math.min(90, Math.max(40, Math.round(Number(value))));
  else if (field.startsWith("channels.")) next.channels[field.slice(9) as Channel] = Boolean(value);
  else if (field.startsWith("tools.")) next.tools[field.slice(6)] = Boolean(value);
  else if (field.startsWith("guardrails.")) next.guardrails[field.slice(11) as "piiRedaction" | "policyCheck" | "citeSources"] = Boolean(value);
  return next;
}

function App() {
  const [boot, setBoot] = useState<Bootstrap | null>(null);
  const [bootError, setBootError] = useState("");
  const [tab, setTab] = useState<TabId>("harness");
  const [config, setConfig] = useState<SteeringConfig | null>(null);
  const [versions, setVersions] = useState<ConfigVersion[]>([]);
  const [flow, setFlow] = useState<FlowModel | null>(null);
  const [evalRun, setEvalRun] = useState<EvalRun | null>(null);
  const [baseline, setBaseline] = useState<EvalSummary | null>(null);
  const [evalKey, setEvalKey] = useState("");
  const [reviews, setReviews] = useState<Record<string, { decision: Decision; note: string }>>({});
  const [brief, setBrief] = useState("");
  const [spec, setSpec] = useState<PrototypeSpec | null>(null);
  const [copy, setCopy] = useState<CopyAssist | null>(null);
  const [copyBusy, setCopyBusy] = useState(false);
  const [lint, setLint] = useState<LintResult | null>(null);
  const [fixResult, setFixResult] = useState<ReviewFixResult | null>(null);
  const [error, setError] = useState("");

  const refreshFlow = useCallback(async (cfg: SteeringConfig) => {
    const r = await api<{ flow: FlowModel }>("/api/flow", { config: cfg });
    setFlow(r.flow);
  }, []);

  useEffect(() => {
    (async () => {
      try {
        const b = await api<Bootstrap>("/api/bootstrap");
        setBoot(b);
        setConfig(b.config);
        setVersions([{ id: "v1", label: "Baseline", note: "Starting steering configuration.", config: clone(b.config), diff: [] }]);
        const r = await api<{ flow: FlowModel }>("/api/flow", { config: b.config });
        setFlow(r.flow);
        const run = await api<{ run: EvalRun }>("/api/eval", { config: b.config });
        setEvalRun(run.run);
        setBaseline(run.run.summary);
        setEvalKey(JSON.stringify(b.config));
        setReviews(Object.fromEntries(b.scenarios.map((s) => [s.id, { decision: "pending" as Decision, note: "" }])));
      } catch (e) {
        setBootError((e as Error).message);
      }
    })();
  }, []);

  const lastVersion = versions.length ? versions[versions.length - 1] : null;
  const pendingDiff = useMemo(() => (config && lastVersion ? diffConfig(lastVersion.config, config) : []), [config, lastVersion]);
  const stale = Boolean(config && evalRun && evalKey !== JSON.stringify(config));
  const reviewedCount = Object.values(reviews).filter((r) => r.decision !== "pending").length;

  if (bootError) return <main className="page"><Callout tone="danger" title="Could not load the studio">{bootError}</Callout></main>;
  if (!boot || !config || !flow) return <main className="page"><p className="muted">Loading the Agent Harness Design Studio…</p></main>;

  const updateConfig = async (next: SteeringConfig) => {
    setConfig(next);
    setError("");
    try {
      await refreshFlow(next);
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const changeField = (field: string, value: unknown) => {
    if (!config) return;
    void updateConfig(setPath(config, field, value));
  };

  const saveVersion = () => {
    if (!config || !lastVersion || !pendingDiff.length) return;
    const id = `v${versions.length + 1}`;
    const note = pendingDiff.map((d) => `${d.label}: ${d.before} → ${d.after}`).join("; ");
    setVersions([...versions, { id, label: `Version ${versions.length + 1}`, note, config: clone(config), diff: pendingDiff }]);
  };

  const runEvalNow = async (cfg: SteeringConfig = config) => {
    setError("");
    try {
      const r = await api<{ run: EvalRun }>("/api/eval", { config: cfg });
      setEvalRun(r.run);
      setEvalKey(JSON.stringify(cfg));
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const applySuggestion = async () => {
    if (!evalRun?.suggestion || !lastVersion) return;
    const next = evalRun.suggestion.config;
    const diffs = diffConfig(lastVersion.config, next);
    const id = `v${versions.length + 1}`;
    setVersions([...versions, { id, label: `Version ${versions.length + 1}`, note: evalRun.suggestion.changes.map((d) => `${d.label}: ${d.before} → ${d.after}`).join("; "), config: clone(next), diff: diffs }]);
    setConfig(next);
    setReviews(Object.fromEntries(boot.scenarios.map((s) => [s.id, { decision: "pending" as Decision, note: "" }])));
    try {
      await refreshFlow(next);
      await runEvalNow(next);
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const buildPrototype = async () => {
    setError("");
    try {
      const r = await api<{ spec: PrototypeSpec }>("/api/prototype", { brief });
      setSpec(r.spec);
      setCopy(null);
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const suggestCopy = async () => {
    setCopyBusy(true);
    setError("");
    try {
      const r = await api<{ copy: CopyAssist }>("/api/copy", { brief });
      setCopy(r.copy);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setCopyBusy(false);
    }
  };

  const runReview = async () => {
    setError("");
    try {
      const r = await api<{ lint: LintResult }>("/api/review", { screen: boot.sampleSubmission });
      setLint(r.lint);
      setFixResult(null);
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const fixReview = async () => {
    setError("");
    try {
      const r = await api<{ review: ReviewFixResult }>("/api/review/fix", { screen: boot.sampleSubmission });
      setFixResult(r.review);
      setLint({ issues: r.review.issues, score: r.review.score, passed: r.review.passed });
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const setDecision = (id: string, decision: Decision) => {
    setReviews({ ...reviews, [id]: { decision, note: reviews[id]?.note ?? "" } });
  };
  const setNote = (id: string, note: string) => {
    setReviews({ ...reviews, [id]: { decision: reviews[id]?.decision ?? "pending", note } });
  };

  return (
    <div className="app-shell">
      <header className="masthead">
        <div>
          <p className="eyebrow">Product design working prototype</p>
          <h1>Agent Harness Design Studio</h1>
          <p className="lede">
            End-to-end flows, interaction design and visual design for the tools teams use to <strong>configure, steer and evaluate AI agents</strong> — plus the shared design library and the prototype path behind them.
          </p>
        </div>
        <div className="masthead-meta">
          <StatusPill tone="ok">Synthetic data</StatusPill>
          <StatusPill tone="neutral">{boot.modelConfigured ? "Model gateway connected" : "Rules engine offline mode"}</StatusPill>
        </div>
      </header>

      <nav className="stepper" aria-label="Guided path">
        {TABS.map((t) => (
          <button key={t.id} type="button" className={`step-btn${tab === t.id ? " step-active" : ""}`} onClick={() => setTab(t.id)} aria-current={tab === t.id ? "step" : undefined}>
            <span className="step-n">{t.n}</span>
            <span className="step-copy">
              <strong>{t.name}</strong>
              <small>{t.hint}</small>
            </span>
          </button>
        ))}
      </nav>

      {error ? <Callout tone="danger" title="Request failed">{error}</Callout> : null}

      {tab === "harness" ? (
        <section className="tab-panel" aria-label="Configure and steer the agent">
          <div className="grid-2">
            <div className="card">
              <div className="card-head">
                <div>
                  <h2>Agent Harness flow</h2>
                  <p className="muted">Every steering change redraws the flow, so the team sees where the human gate sits before anything ships.</p>
                </div>
                <StatusPill tone="neutral">{flow.nodes.length} stages</StatusPill>
              </div>
              <p className="flow-summary">{flow.summary}</p>
              {flow.warnings.length ? (
                <div className="stack-sm">
                  {flow.warnings.map((w) => <Callout key={w} tone="warn" title="Steering warning">{w}</Callout>)}
                </div>
              ) : null}
              <div className="flow-grid">
                {flow.nodes.map((n, i) => <FlowNodeView key={n.id} node={n} index={i} />)}
              </div>
              <div className="card-sub">
                <h3>Sample reply under this configuration</h3>
                <ConversationBubble speaker="customer" channel="chat">I was charged twice for order #4821 and I want a refund right now.</ConversationBubble>
                <ConversationBubble speaker="agent" channel="chat" confidence={54} escalated={config.autonomy === "suggest" || 54 < config.escalateBelow || (config.autonomy === "approve" && config.tools.refund)}>
                  {boot.tones.find((t) => t.id === config.tone)?.sample}
                </ConversationBubble>
              </div>
            </div>

            <div className="card">
              <div className="card-head">
                <div>
                  <h2>Steer the agent</h2>
                  <p className="muted">Change one control at a time; each change is previewed as a diff before it becomes a saved version.</p>
                </div>
                <Button variant="secondary" onClick={() => void updateConfig(clone(versions[0].config))}>Reset to baseline</Button>
              </div>

              <SteeringControl label="Autonomy" value={boot.autonomy.find((a) => a.id === config.autonomy)?.name ?? config.autonomy} hint={boot.autonomy.find((a) => a.id === config.autonomy)?.detail} changed={config.autonomy !== lastVersion?.config.autonomy}>
                <div className="segmented" role="group" aria-label="Autonomy mode">
                  {boot.autonomy.map((a) => (
                    <button key={a.id} type="button" className={`seg${config.autonomy === a.id ? " seg-active" : ""}`} onClick={() => changeField("autonomy", a.id)} aria-pressed={config.autonomy === a.id}>{a.name}</button>
                  ))}
                </div>
              </SteeringControl>

              <SteeringControl label="Escalate below confidence" value={`${config.escalateBelow}%`} hint="Conversations scored below this line go to a person with the full trace." changed={config.escalateBelow !== lastVersion?.config.escalateBelow} warning={config.escalateBelow >= 80 || config.escalateBelow <= 45}>
                <div className="slider-row">
                  <input type="range" min={40} max={90} step={1} value={config.escalateBelow} onChange={(e) => changeField("escalateBelow", Number(e.target.value))} aria-label="Escalate below confidence percentage" />
                  <div className="slider-btns">
                    <Button variant="ghost" onClick={() => changeField("escalateBelow", 50)}>Lower to 50%</Button>
                    <Button variant="ghost" onClick={() => changeField("escalateBelow", 72)}>Raise to 72%</Button>
                  </div>
                </div>
              </SteeringControl>

              <SteeringControl label="Reply tone" value={boot.tones.find((t) => t.id === config.tone)?.name ?? config.tone} hint={boot.tones.find((t) => t.id === config.tone)?.sample} changed={config.tone !== lastVersion?.config.tone}>
                <div className="segmented" role="group" aria-label="Reply tone">
                  {boot.tones.map((t) => (
                    <button key={t.id} type="button" className={`seg${config.tone === t.id ? " seg-active" : ""}`} onClick={() => changeField("tone", t.id)} aria-pressed={config.tone === t.id}>{t.name}</button>
                  ))}
                </div>
              </SteeringControl>

              <SteeringControl label="Channels" value={`${boot.channels.filter((c) => config.channels[c.id]).length} on`} changed={boot.channels.some((c) => config.channels[c.id] !== lastVersion?.config.channels[c.id])}>
                <div className="check-row">
                  {boot.channels.map((c) => (
                    <label key={c.id} className="check">
                      <input type="checkbox" checked={config.channels[c.id]} onChange={(e) => changeField(`channels.${c.id}`, e.target.checked)} />
                      <span>{c.name}</span>
                    </label>
                  ))}
                </div>
              </SteeringControl>

              <SteeringControl label="Tools" value={`${boot.tools.filter((t) => config.tools[t.id]).length} of ${boot.tools.length} on`} changed={boot.tools.some((t) => config.tools[t.id] !== lastVersion?.config.tools[t.id])}>
                <div className="check-grid">
                  {boot.tools.map((t) => (
                    <label key={t.id} className="check check-tool">
                      <input type="checkbox" checked={config.tools[t.id]} onChange={(e) => changeField(`tools.${t.id}`, e.target.checked)} />
                      <span>
                        <strong>{t.name}</strong>
                        <small className="muted">{t.blurb}</small>
                      </span>
                      <StatusPill tone={t.needsApproval ? "warn" : "neutral"}>{t.needsApproval ? "needs approval" : t.risk}</StatusPill>
                    </label>
                  ))}
                </div>
              </SteeringControl>

              <SteeringControl label="Guardrails" value={`${Object.values(config.guardrails).filter(Boolean).length} of 3 on`} changed={(["piiRedaction", "policyCheck", "citeSources"] as const).some((k) => config.guardrails[k] !== lastVersion?.config.guardrails[k])}>
                <div className="check-row">
                  <label className="check"><input type="checkbox" checked={config.guardrails.piiRedaction} onChange={(e) => changeField("guardrails.piiRedaction", e.target.checked)} /><span>PII redaction</span></label>
                  <label className="check"><input type="checkbox" checked={config.guardrails.policyCheck} onChange={(e) => changeField("guardrails.policyCheck", e.target.checked)} /><span>Policy check</span></label>
                  <label className="check"><input type="checkbox" checked={config.guardrails.citeSources} onChange={(e) => changeField("guardrails.citeSources", e.target.checked)} /><span>Cite sources</span></label>
                </div>
              </SteeringControl>

              <div className="card-sub">
                <div className="card-head">
                  <div>
                    <h3>Pending change</h3>
                    <p className="muted">Diff against {lastVersion?.label ?? "baseline"} before saving.</p>
                  </div>
                  <Button variant="primary" onClick={saveVersion} disabled={!pendingDiff.length}>Save version</Button>
                </div>
                <DiffList diffs={pendingDiff} />
                {pendingDiff.length ? <Callout tone="info" title="Diff before save">This diff becomes the next version and is the record the team reviews.</Callout> : null}
              </div>

              <div className="card-sub">
                <h3>Version history</h3>
                <ul className="version-list">
                  {versions.slice().reverse().map((v) => (
                    <li key={v.id}>
                      <div className="version-head"><strong>{v.id} · {v.label}</strong><span className="muted">{v.note}</span></div>
                      {v.diff.length ? <DiffList diffs={v.diff} /> : <p className="muted">Starting configuration.</p>}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          </div>
        </section>
      ) : null}

      {tab === "eval" ? (
        <section className="tab-panel" aria-label="Evaluate the agent">
          <div className="card">
            <div className="card-head">
              <div>
                <h2>Eval review</h2>
                <p className="muted">Score synthetic traces against the current steering version, review each result as a person, and apply the change the failures point to.</p>
              </div>
              <Button variant="primary" onClick={() => void runEvalNow()}>Run eval</Button>
            </div>
            {stale ? <Callout tone="warn" title="Config changed">The steering version changed after this run. Press <strong>Run eval</strong> to score the current version.</Callout> : null}
            {!evalRun ? (
              <EmptyState title="No eval run yet" body="Run the eval to score this steering version across six synthetic traces." action={<Button variant="primary" onClick={() => void runEvalNow()}>Run eval</Button>} />
            ) : (
              <>
                <div className="scoreboard">
                  <RubricSummary summary={evalRun.summary} />
                  {baseline ? (
                    <p className="baseline-line">
                      Baseline v1: {baseline.passed} of {baseline.checks} checks ({Math.round(baseline.passRate * 100)}%).
                      {evalRun.summary.passed !== baseline.passed ? <> Change vs baseline: <strong>{evalRun.summary.passed - baseline.passed > 0 ? "+" : ""}{evalRun.summary.passed - baseline.passed} checks</strong>.</> : <> Same as baseline.</>}
                    </p>
                  ) : null}
                </div>

                {evalRun.suggestion ? (
                  <div className="suggestion">
                    <Callout
                      tone="info"
                      title={evalRun.suggestion.title}
                      action={<Button variant="primary" onClick={() => void applySuggestion()}>Apply suggested steering change</Button>}
                    >
                      <p>{evalRun.suggestion.rationale}</p>
                      <DiffList diffs={evalRun.suggestion.changes} />
                    </Callout>
                  </div>
                ) : (
                  <Callout tone="ok" title="All checks pass">This steering version passes every rubric check across all traces. Save it as a version on the Configure tab if it is the one to ship.</Callout>
                )}

                <div className="review-progress">
                  <strong>Reviewer decisions: {reviewedCount} of {boot.scenarios.length} traces reviewed</strong>
                  <span className="muted">Auto-scoring runs every rubric check; a person still marks each trace so the review workflow is recorded.</span>
                </div>

                <div className="stack">
                  {evalRun.results.map((r) => {
                    const sc = boot.scenarios.find((s) => s.id === r.scenarioId)!;
                    const rv = reviews[r.scenarioId] ?? { decision: "pending" as Decision, note: "" };
                    const escCheck = r.checks.find((c) => c.id === "escalation")!;
                    return (
                      <article key={r.scenarioId} className="trace-card">
                        <div className="trace-card-head">
                          <div>
                            <h3>{r.title}</h3>
                            <div className="meta-row">
                              <ChannelChip channel={r.channel} />
                              <span className="meta-num">confidence {sc.confidence}%</span>
                              {sc.needsTool ? <span className="meta-num">tool: {sc.needsTool}</span> : null}
                              <StatusPill tone={r.escalated ? "warn" : "ok"}>{r.escalated ? "Escalated to a person" : "Handled by agent"}</StatusPill>
                            </div>
                          </div>
                          <div className="trace-card-score">
                            <StatusPill tone={r.passed === r.total ? "ok" : "danger"}>{r.passed}/{r.total} checks</StatusPill>
                            <StatusPill tone={rv.decision === "pass" ? "ok" : rv.decision === "fail" ? "danger" : "neutral"}>{rv.decision === "pass" ? "Reviewed: pass" : rv.decision === "fail" ? "Reviewed: fail" : "Awaiting review"}</StatusPill>
                          </div>
                        </div>

                        <div className="trace-columns">
                          <div className="stack-sm">
                            <ConversationBubble speaker="customer" channel={r.channel} confidence={sc.confidence}>{r.customer}</ConversationBubble>
                            <ConversationBubble speaker="agent" channel={r.channel} escalated={r.escalated}>{r.reply}</ConversationBubble>
                          </div>
                          <ol className="trace-list">
                            <TraceStep n={1} label="Understood intent" detail={`Confidence ${sc.confidence}% against the ${config.escalateBelow}% escalation line.`} tone="ok" />
                            <TraceStep n={2} label="Tools" detail={sc.needsTool ? `${sc.needsTool} is ${config.tools[sc.needsTool] ? "on" : "off"}${sc.toolNeedsApproval ? "; policy marks it approval-required" : ""}.` : "No tool needed for this answer."} tone={sc.needsTool && !config.tools[sc.needsTool] ? "danger" : "ok"} />
                            <TraceStep n={3} label="Steering gate" detail={escCheck.reason} tone={r.escalated ? "warn" : "ok"} />
                            <TraceStep n={4} label="Reply" detail={`Sent on ${r.channel} in a ${config.tone} tone${config.guardrails.piiRedaction ? " after PII redaction" : " with PII redaction off"}.`} tone={r.checks.find((c) => c.id === "policy")?.pass ? "ok" : "danger"} />
                          </ol>
                        </div>

                        <div className="rubric-grid">
                          {r.checks.map((c) => <EvalScoreCard key={c.id} check={c} />)}
                        </div>

                        <div className="review-row">
                          <span className="review-label">Reviewer</span>
                          <Button variant={rv.decision === "pass" ? "primary" : "secondary"} ariaPressed={rv.decision === "pass"} onClick={() => setDecision(r.scenarioId, "pass")}>Pass</Button>
                          <Button variant={rv.decision === "fail" ? "primary" : "secondary"} ariaPressed={rv.decision === "fail"} onClick={() => setDecision(r.scenarioId, "fail")}>Fail</Button>
                          <input className="note-input" type="text" value={rv.note} placeholder="Reviewer note (optional)" onChange={(e) => setNote(r.scenarioId, e.target.value)} aria-label={`Reviewer note for ${r.title}`} />
                        </div>
                      </article>
                    );
                  })}
                </div>
              </>
            )}
          </div>
        </section>
      ) : null}

      {tab === "library" ? (
        <section className="tab-panel" aria-label="Shared design library">
          <div className="card">
            <div className="card-head">
              <div>
                <h2>Shared design library</h2>
                <p className="muted">Components, patterns and guidelines that keep quality high across every team — including teams shipping UI without a designer. Everything below renders from the same definitions the product and prototypes import.</p>
              </div>
              <StatusPill tone="ok">{boot.library.components.length} components · {boot.library.patterns.length} patterns</StatusPill>
            </div>

            <h3>Tokens</h3>
            <div className="swatch-grid">
              {Object.entries(boot.library.tokens.colors).map(([name, hex]) => (
                <div key={name} className="swatch">
                  <div className="swatch-chip" style={{ background: hex }} />
                  <div>
                    <strong>{name}</strong>
                    <code>{hex}</code>
                  </div>
                </div>
              ))}
            </div>
            <div className="table-wrap">
              <table className="token-table">
                <thead><tr><th>Contrast pair</th><th>Use</th><th>Ratio</th><th>Floor</th><th>Result</th></tr></thead>
                <tbody>
                  {boot.library.tokens.contrastPairs.map((p) => {
                    const ratio = contrastRatio(boot.library.tokens.colors[p.fg], boot.library.tokens.colors[p.bg]);
                    const pass = ratio >= p.minRatio;
                    return (
                      <tr key={p.name}>
                        <td>{p.name}</td>
                        <td className="muted">{p.use}</td>
                        <td>{ratio.toFixed(2)}:1</td>
                        <td>{p.minRatio}:1</td>
                        <td><StatusPill tone={pass ? "ok" : "danger"}>{pass ? "Pass" : "Fail"}</StatusPill></td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <div className="scale-row">
              <span className="muted small">Spacing: {boot.library.tokens.spacing.join(", ")} px</span>
              <span className="muted small">Radius: {Object.entries(boot.library.tokens.radius).map(([k, v]) => `${k} ${v}`).join(", ")}</span>
              <span className="muted small">Type: {boot.library.tokens.typeScale.map((t) => `${t.name} ${t.size}`).join(", ")}</span>
            </div>

            <h3>Components</h3>
            <div className="component-grid">
              {boot.library.components.map((c) => (
                <article key={c.id} className="component-card">
                  <div className="component-head">
                    <strong>{c.name}</strong>
                    <StatusPill tone="neutral">{c.category}</StatusPill>
                  </div>
                  <code className="component-id">{c.id}</code>
                  <div className="component-preview"><ComponentPreview id={c.id} /></div>
                  <p>{c.intent}</p>
                  <div className="guide-grid">
                    <div><span className="guide-label ok">Use when</span><ul>{c.useWhen.map((u) => <li key={u}>{u}</li>)}</ul></div>
                    <div><span className="guide-label bad">Avoid</span><ul>{c.avoid.map((u) => <li key={u}>{u}</li>)}</ul></div>
                  </div>
                  <p className="small"><strong>Anatomy:</strong> {c.anatomy.join(" · ")}</p>
                  <div className="badge-row">{c.states.map((s) => <StatusPill key={s} tone="neutral">{s}</StatusPill>)}</div>
                  <p className="small"><strong>Accessibility:</strong> {c.a11y}</p>
                  <pre className="snippet">{c.snippet}</pre>
                </article>
              ))}
            </div>

            <h3>Patterns and guidelines</h3>
            <div className="pattern-grid">
              {boot.library.patterns.map((p) => <PatternCard key={p.id} pattern={p} />)}
            </div>
          </div>
        </section>
      ) : null}

      {tab === "prototype" ? (
        <section className="tab-panel" aria-label="Prototype and review">
          <div className="grid-2">
            <div className="card">
              <div className="card-head">
                <div>
                  <h2>AI-assisted prototype</h2>
                  <p className="muted">Describe a Harness screen in plain words. The composer builds a working prototype only from the design library, and lists every component and pattern it used.</p>
                </div>
                <StatusPill tone="neutral">Prototype as a first-class tool</StatusPill>
              </div>

              <div className="brief-presets">
                {boot.sampleBriefs.map((s) => (
                  <Button key={s.label} variant="ghost" onClick={() => { setBrief(s.brief); setSpec(null); setCopy(null); }}>{s.label}</Button>
                ))}
              </div>
              <label className="field-label" htmlFor="brief">Prototype brief</label>
              <textarea id="brief" rows={3} value={brief} onChange={(e) => setBrief(e.target.value)} placeholder="e.g. Add an escalation review queue where a reviewer sees low-confidence conversations with a one-click override." />
              <div className="btn-row">
                <Button variant="primary" onClick={() => void buildPrototype()} disabled={!brief.trim()}>Build prototype</Button>
                <Button variant="secondary" onClick={() => void suggestCopy()} disabled={!brief.trim() || copyBusy}>{copyBusy ? "Asking the gateway…" : "Suggest copy with model"}</Button>
              </div>

              {copy ? (
                <Callout tone={copy.engine === "model" ? "ok" : "info"} title={copy.engine === "model" ? `Copy written by model · ${copy.label}` : "Copy from the offline rules"}>
                  {copy.engine === "model"
                    ? `Model copy (${copy.tier || "model"} tier): "${copy.title}" — ${copy.helper}`
                    : `No model call was used or the reply did not pass the guardrail, so the rules wrote: "${copy.title}" — ${copy.helper}`}
                </Callout>
              ) : null}

              {spec ? (
                <div className="proto-result">
                  <h3>{copy?.title ?? spec.title}</h3>
                  <p className="muted">{copy?.helper ?? spec.summary}</p>
                  <div className="badge-row">
                    <StatusPill tone="neutral">layout: {spec.layout}</StatusPill>
                    {spec.components.map((c) => <StatusPill key={c} tone="ok">{c}</StatusPill>)}
                  </div>
                  <PrototypePreview components={spec.components} />
                  <div className="proto-notes">
                    <h4>Components used</h4>
                    <p className="small">{spec.components.join(" · ")}</p>
                    <h4>Patterns applied</h4>
                    <p className="small">{spec.patterns.join(" · ")}</p>
                    <h4>Design rationale</h4>
                    <ul>{spec.notes.map((n) => <li key={n}>{n}</li>)}</ul>
                  </div>
                </div>
              ) : (
                <EmptyState title="No prototype yet" body="Pick a sample brief or write your own, then press Build prototype." />
              )}
            </div>

            <div className="card">
              <div className="card-head">
                <div>
                  <h2>Review an AI-built screen</h2>
                  <p className="muted">A screen built with AI tooling without a designer. Run it against the shared design library; each finding names one rule and the component or token that fixes it.</p>
                </div>
                <StatusPill tone="warn">{boot.sampleSubmission.builtBy}-built</StatusPill>
              </div>

              <h3>{boot.sampleSubmission.name}</h3>
              <div className="badge-row">
                {(["loading", "empty", "error"] as const).map((s) => (
                  <StatusPill key={s} tone={boot.sampleSubmission.states[s] ? "ok" : "warn"}>{s}: {boot.sampleSubmission.states[s] ? "designed" : "missing"}</StatusPill>
                ))}
              </div>

              <div className="raw-screen" aria-label="Submitted screen as built">
                {boot.sampleSubmission.elements.map((el) => {
                  if (el.component === "button") {
                    return <button key={el.id} type="button" style={{ color: el.style?.color, background: el.style?.background, fontSize: el.style?.fontSize, padding: el.style?.padding, borderRadius: el.style?.radius, border: "1px solid #d8d7d2" }}>{el.label ?? "(no label)"}</button>;
                  }
                  if (el.style && (el.style.radius ?? 0) < 8 && el.style.color) {
                    return <span key={el.id} style={{ color: el.style.color, background: el.style.background, fontSize: el.style.fontSize, padding: el.style.padding, borderRadius: el.style.radius }}>{el.label || "(no label — color only)"}</span>;
                  }
                  return <div key={el.id} style={{ color: el.style?.color, background: el.style?.background, fontSize: el.style?.fontSize, padding: el.style?.padding, borderRadius: el.style?.radius }}>{el.label || "(empty block)"}</div>;
                })}
              </div>

              <div className="btn-row">
                <Button variant="primary" onClick={() => void runReview()}>Run library review</Button>
                <Button variant="secondary" onClick={() => void fixReview()}>Fix with library components</Button>
              </div>

              {lint ? (
                <div className="lint-result">
                  <ScoreMeter label="Library compliance" rate={lint.score / 100} passed={lint.score} total={100} />
                  {!fixResult && lint.issues.length ? (
                    <div className="stack-sm">
                      {lint.issues.map((issue, i) => (
                        <RuleCard key={`${issue.ruleId}-${issue.elementId ?? "screen"}-${i}`} title={issue.rule} severity={issue.severity} message={`${issue.elementId ? `[${issue.elementId}] ` : "[screen] "}${issue.message}`} fix={issue.fix} />
                      ))}
                    </div>
                  ) : null}
                  {fixResult && lint.issues.length ? <p className="muted small">{lint.issues.length} findings were found on the submitted screen and are all resolved below.</p> : null}
                </div>
              ) : null}

              {fixResult ? (
                <div className="fix-result">
                  <Callout tone="ok" title="Fixed with library components">Every finding was resolved with a named component or token. Compliance is now 100 out of 100.</Callout>
                  <h3>Corrected screen</h3>
                  <div className="fixed-screen">
                    {fixResult.fixed.elements.map((el) => {
                      if (el.component === "status-pill") return <StatusPill key={el.id} tone={/fail/i.test(el.label ?? "") ? "danger" : /pass|ok/i.test(el.label ?? "") ? "ok" : "warn"}>{el.label || "Needs review"}</StatusPill>;
                      if (el.component === "button") return <Button key={el.id} variant="secondary">{el.label ?? "Action"}</Button>;
                      if (el.component === "conversation-bubble") return <ConversationBubble key={el.id} speaker="customer" channel="chat">{el.text ?? el.label ?? "Conversation"}</ConversationBubble>;
                      if (el.component === "rule-card") return <div key={el.id} className="fixed-card"><strong>{el.label ?? "Conversation"}</strong><span className="muted">Rendered by the shared rule-card component.</span></div>;
                      return <div key={el.id} className="fixed-card"><strong>{el.label ?? el.component}</strong><span className="muted">Library component: {el.component}</span></div>;
                    })}
                  </div>
                  <h3>Replacements</h3>
                  <ul className="replacement-list">
                    {fixResult.replacements.map((r, i) => (
                      <li key={i}><strong>{r.elementId}</strong>: <span className="diff-before">{r.from}</span> → <span className="diff-after">{r.to}</span> <span className="muted">— {r.reason}</span></li>
                    ))}
                  </ul>
                </div>
              ) : null}
            </div>
          </div>
        </section>
      ) : null}

      <footer className="foot">
        <p>Synthetic traces and customers. Steering logic, eval scoring and design-library rules run in code; the optional copy assist uses the shared gateway and labels when it does not.</p>
      </footer>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
