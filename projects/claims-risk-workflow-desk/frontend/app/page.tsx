"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  api,
  money,
  post,
  postWithStatus,
  type AuditEntry,
  type ClaimDetail,
  type ClaimSummary,
  type Decision,
  type EvalReport,
  type Extraction,
  type Job,
  type QueueRow,
  type Risk,
} from "@/lib/api";

const FEED_KEY = "overnight-claim-feed-2026-12-18";

function BandChip({ band }: { band: string }) {
  return <span className={`band ${band}`}>{band}</span>;
}

function DriverTable({ risk }: { risk: Risk }) {
  return (
    <table>
      <thead>
        <tr>
          <th>Driver</th>
          <th>Points</th>
          <th>Source</th>
          <th>Evidence</th>
        </tr>
      </thead>
      <tbody>
        {risk.drivers.map((driver, index) => (
          <tr key={`${driver.code}-${index}`}>
            <td>{driver.label}</td>
            <td className={`points ${driver.points >= 0 ? "pos" : "neg"}`}>
              {driver.points > 0 ? `+${driver.points}` : driver.points}
            </td>
            <td>
              <span className="pill">{driver.source}</span>
            </td>
            <td className="mono">{driver.evidence}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function ExtractionPanel({
  extraction,
  busy,
  onRead,
}: {
  extraction: Extraction | null;
  busy: string | null;
  onRead: (mode: "auto" | "rules") => void;
}) {
  return (
    <div>
      <div className="button-row">
        <button className="primary" onClick={() => onRead("auto")} disabled={busy !== null} data-testid="read-note-ai">
          {busy === "auto" ? "Reading note with AI..." : "1. Read note with AI"}
        </button>
        <button onClick={() => onRead("rules")} disabled={busy !== null} data-testid="read-note-rules">
          {busy === "rules" ? "Running rules..." : "Rules only (no model)"}
        </button>
      </div>
      {extraction && (
        <div data-testid="extraction">
          <div className={`tier ${extraction.tier}`} data-testid="tier-label">
            <strong>Reader:</strong> {extraction.mode_used === "ai" ? "model" : "deterministic rules"} · <strong>Tier:</strong>{" "}
            {extraction.tier} — {extraction.tier_label}
            {extraction.model_note ? <div className="small">{extraction.model_note}</div> : null}
          </div>
          <div className="small" style={{ marginTop: 8 }}>
            Score before note signals: <strong>{extraction.risk_before.score}</strong> ({extraction.risk_before.band}) → after:{" "}
            <strong data-testid="score-after">{extraction.risk_after.score}</strong> ({extraction.risk_after.band})
          </div>
          <h3>Accepted signals ({extraction.accepted.length})</h3>
          <div className="signals" data-testid="accepted-signals">
            {extraction.accepted.length === 0 && <span className="small">No signals accepted.</span>}
            {extraction.accepted.map((signal) => (
              <div className="signal" key={signal.code}>
                <strong className="mono">{signal.code}</strong> <span className="pill">{signal.source}</span>
                <span className="quote">&ldquo;{signal.quote}&rdquo;</span>
              </div>
            ))}
          </div>
          <h3>Rejected signals ({extraction.rejected.length})</h3>
          <div className="signals" data-testid="rejected-signals">
            {extraction.rejected.length === 0 && <span className="small">Nothing rejected.</span>}
            {extraction.rejected.map((signal, index) => (
              <div className="signal rejected" key={`${signal.code}-${index}`}>
                <strong className="mono">{signal.code || "(no code)"}</strong> — {signal.reason}
                {signal.quote ? <span className="quote">&ldquo;{signal.quote}&rdquo;</span> : null}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function IntegrationPanel({
  job,
  message,
  busy,
  onStart,
}: {
  job: Job | null;
  message: string | null;
  busy: boolean;
  onStart: () => void;
}) {
  return (
    <div className="card" data-testid="integration-panel">
      <div className="section-head">
        <div>
          <h2>3. Claim-feed integration (async, event-driven)</h2>
          <p className="hint">
            The POST returns 202 immediately and a worker thread drains the queue: receive → validate → enrich → score →
            route. It retries a simulated transient timeout, dead-letters the malformed record and writes outbox events.
          </p>
        </div>
        <button className="primary" onClick={onStart} disabled={busy} data-testid="start-integration">
          {busy ? "Submitting..." : "Start claim-feed integration"}
        </button>
      </div>
      {message && (
        <div className="banner" data-testid="integration-message">
          {message}
        </div>
      )}
      {job && (
        <div data-testid="job-panel">
          <div className="small" style={{ marginTop: 10 }}>
            Job <code>{job.id}</code> · key <code>{job.idempotency_key}</code> ·{" "}
            <strong data-testid="job-status">{job.status}</strong> · {job.progress}%
          </div>
          <div className="progress">
            <div style={{ width: `${job.progress}%` }} />
          </div>
          <div className="stages">
            {job.stages.map((stage) => (
              <div className={`stage ${stage.status}`} key={stage.name}>
                <div className="name">
                  <span className="dot" />
                  {stage.name}
                </div>
                <div className="detail">{stage.detail || stage.status}</div>
              </div>
            ))}
          </div>
          <h3>Events ({job.events.length})</h3>
          <div className="events" data-testid="event-feed">
            {job.events.map((event) => (
              <div className="event" key={event.seq}>
                <span className="t">+{event.offset_ms}ms</span>
                <span>
                  <span className="type">{event.type}</span> {event.message}
                </span>
              </div>
            ))}
          </div>
          {job.items.length > 0 && (
            <>
              <h3>Ingested claims ({job.items.length})</h3>
              <table data-testid="job-items">
                <thead>
                  <tr>
                    <th>Claim</th>
                    <th>Score</th>
                    <th>Band</th>
                    <th>Routed action</th>
                    <th>Note signals</th>
                  </tr>
                </thead>
                <tbody>
                  {job.items.map((item) => (
                    <tr key={item.claim_id}>
                      <td className="mono">{item.claim_id}</td>
                      <td>{item.score}</td>
                      <td>
                        <BandChip band={item.band} />
                      </td>
                      <td>{item.action_label}</td>
                      <td className="mono">{item.signals.join(", ") || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
          {job.dead_letters.length > 0 && (
            <>
              <h3>Dead-letter queue ({job.dead_letters.length})</h3>
              <table data-testid="dead-letters">
                <thead>
                  <tr>
                    <th>Record</th>
                    <th>Reason</th>
                  </tr>
                </thead>
                <tbody>
                  {job.dead_letters.map((dead) => (
                    <tr key={dead.claim_id}>
                      <td className="mono">{dead.claim_id}</td>
                      <td>{dead.reason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
          {job.outbox.length > 0 && (
            <>
              <h3>Outbox events ({job.outbox.length})</h3>
              <div className="small" data-testid="outbox">
                {job.outbox.map((event) => (
                  <div key={event.claim_id} className="mono">
                    {event.type} · {event.claim_id} · score {event.payload.score} · {event.payload.band}
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}

export default function Home() {
  const [claims, setClaims] = useState<ClaimSummary[]>([]);
  const [selectedId, setSelectedId] = useState<string>("CLM-2041");
  const [detail, setDetail] = useState<ClaimDetail | null>(null);
  const [queue, setQueue] = useState<QueueRow[]>([]);
  const [audit, setAudit] = useState<{ entries: AuditEntry[]; verified: boolean }>({ entries: [], verified: true });
  const [extraction, setExtraction] = useState<Extraction | null>(null);
  const [noteBusy, setNoteBusy] = useState<string | null>(null);
  const [job, setJob] = useState<Job | null>(null);
  const [integrationMessage, setIntegrationMessage] = useState<string | null>(null);
  const [integrationBusy, setIntegrationBusy] = useState(false);
  const [decisionAction, setDecisionAction] = useState<string>("nurse_call_24h");
  const [reviewer, setReviewer] = useState<string>("adjuster-1");
  const [decisionNote, setDecisionNote] = useState<string>("");
  const [decisionMessage, setDecisionMessage] = useState<string | null>(null);
  const [evalReport, setEvalReport] = useState<EvalReport | null>(null);
  const [evalBusy, setEvalBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [actions, setActions] = useState<Record<string, string>>({});

  const refreshSide = useCallback(async () => {
    try {
      const [claimsRes, queueRes, auditRes] = await Promise.all([
        api<{ claims: ClaimSummary[]; actions: Record<string, string> }>("/api/claims"),
        api<{ queue: QueueRow[] }>("/api/intervention-queue"),
        api<{ entries: AuditEntry[]; verified: boolean }>("/api/audit"),
      ]);
      setClaims(claimsRes.claims);
      setActions(claimsRes.actions);
      setQueue(queueRes.queue);
      setAudit(auditRes);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, []);

  const loadDetail = useCallback(async (id: string) => {
    try {
      const fresh = await api<ClaimDetail>(`/api/claims/${id}`);
      setDetail(fresh);
      setExtraction(fresh.extraction);
      setDecisionAction(fresh.decision?.action ?? fresh.risk.action);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, []);

  useEffect(() => {
    refreshSide();
    (async () => {
      try {
        const jobs = await api<{ jobs: { id: string }[] }>("/api/jobs");
        if (jobs.jobs.length > 0) {
          const latest = await api<Job>(`/api/jobs/${jobs.jobs[0].id}`);
          setJob(latest);
        }
      } catch {
        /* first load has no jobs */
      }
    })();
  }, [refreshSide]);

  useEffect(() => {
    loadDetail(selectedId);
  }, [selectedId, loadDetail]);

  useEffect(() => {
    if (!job || (job.status !== "queued" && job.status !== "running")) return;
    const timer = setInterval(async () => {
      try {
        const fresh = await api<Job>(`/api/jobs/${job.id}`);
        setJob(fresh);
        if (fresh.status === "completed" || fresh.status === "failed") {
          refreshSide();
          loadDetail(selectedId);
        }
      } catch {
        /* keep last state */
      }
    }, 400);
    return () => clearInterval(timer);
  }, [job, refreshSide, loadDetail, selectedId]);

  const readNote = async (mode: "auto" | "rules") => {
    if (!detail) return;
    setNoteBusy(mode);
    setError(null);
    try {
      const result = await post<Extraction>(`/api/claims/${detail.id}/read-note`, { mode });
      setExtraction(result);
      setDetail((current) =>
        current ? { ...current, extraction: result, risk: result.risk_after, risk_baseline: result.risk_before } : current,
      );
      setDecisionAction((current) => (current ? current : result.risk_after.action));
      await refreshSide();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setNoteBusy(null);
    }
  };

  const saveDecision = async (decision: "confirm" | "override") => {
    if (!detail) return;
    setError(null);
    setDecisionMessage(null);
    try {
      const record = await post<Decision>(`/api/claims/${detail.id}/decision`, {
        decision,
        action: decision === "confirm" ? detail.risk.action : decisionAction,
        reviewer,
        note: decisionNote,
      });
      setDetail((current) => (current ? { ...current, decision: record } : current));
      setDecisionMessage(`${decision === "confirm" ? "Confirmed" : "Overrode"} to "${record.action_label}" by ${record.reviewer}.`);
      await refreshSide();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  };

  const startIntegration = async () => {
    setIntegrationBusy(true);
    setError(null);
    try {
      const result = await postWithStatus<{ job_id: string; created: boolean; job: Job }>("/api/integrations/claim-feed", {
        idempotency_key: FEED_KEY,
      });
      setJob(result.body.job);
      setIntegrationMessage(
        result.body.created
          ? `HTTP ${result.status} Accepted — job ${result.body.job_id} queued; the request returned before any work ran.`
          : `HTTP ${result.status} OK — job ${result.body.job_id} already exists for idempotency key "${FEED_KEY}"; no duplicate import.`,
      );
      await refreshSide();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setIntegrationBusy(false);
    }
  };

  const runChecks = async () => {
    setEvalBusy(true);
    try {
      const report = await post<EvalReport>("/api/eval", {});
      setEvalReport(report);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setEvalBusy(false);
    }
  };

  const actionOptions = useMemo(() => Object.entries(actions), [actions]);
  const recommended = detail?.risk.action ?? "";
  const latestAudit = useMemo(() => [...audit.entries].reverse().slice(0, 8), [audit.entries]);

  return (
    <main className="page">
      <header className="top">
        <div>
          <h1>Claims Risk Workflow Desk</h1>
          <p className="subtitle">
            A P&amp;C claim-risk desk: score incoming claims with a deterministic rubric, read unstructured intake notes
            with a model whose quotes are checked against the note, and route high-cost claims to early intervention
            through an asynchronous, event-driven integration worker.
          </p>
        </div>
        <div className="pills">
          <span className="pill">Next.js · React · TypeScript</span>
          <span className="pill">Django REST</span>
          <span className="pill">Event-driven worker</span>
          <span className="pill">Shared LLM gateway</span>
        </div>
      </header>

      <div className="guide">
        <span>
          <b>1</b> Pick a claim
        </span>
        <span>
          <b>2</b> Read the note with AI — quotes must appear in the note
        </span>
        <span>
          <b>3</b> Start the claim-feed integration and watch the worker
        </span>
        <span>
          <b>4</b> Confirm or override the routed action
        </span>
        <span>
          <b>5</b> Run the checks
        </span>
      </div>

      {error && (
        <div className="banner error" data-testid="error">
          {error}
        </div>
      )}

      <div className="layout">
        <div className="col">
          <div className="card">
            <div className="section-head">
              <div>
                <h2>Claims queue</h2>
                <p className="hint">All people, notes and figures are synthetic. PII is masked before display and before any model call.</p>
              </div>
            </div>
            <div className="claim-list" data-testid="claim-list">
              {claims.map((claim) => (
                <button
                  key={claim.id}
                  className={`claim-row ${claim.id === selectedId ? "selected" : ""}`}
                  onClick={() => setSelectedId(claim.id)}
                  data-testid={`claim-row-${claim.id}`}
                >
                  <span>
                    <span className="id">{claim.id}</span>{" "}
                    <span className="meta">
                      · {claim.claimant} · {claim.line}
                    </span>
                    <div className="meta">
                      {claim.injury} · {money(claim.projected_medical)} projected · {claim.action_label}
                      {claim.reviewed ? " · reviewed" : ""}
                    </div>
                  </span>
                  <span style={{ textAlign: "right" }}>
                    <BandChip band={claim.band} />
                    <div className="mono" style={{ marginTop: 3 }}>
                      {claim.score}
                    </div>
                  </span>
                </button>
              ))}
            </div>
          </div>

          <div className="card">
            <div className="section-head">
              <div>
                <h2>Intervention queue</h2>
                <p className="hint">High and elevated claims with their routed action and reviewer decision.</p>
              </div>
            </div>
            <table data-testid="queue-table" style={{ marginTop: 8 }}>
              <thead>
                <tr>
                  <th>Claim</th>
                  <th>Score</th>
                  <th>Action</th>
                  <th>Review</th>
                </tr>
              </thead>
              <tbody>
                {queue.map((row) => (
                  <tr key={row.claim_id}>
                    <td className="mono">
                      <button
                        onClick={() => setSelectedId(row.claim_id)}
                        style={{ border: "none", padding: 0, background: "none", color: "var(--accent)", cursor: "pointer" }}
                      >
                        {row.claim_id}
                      </button>
                    </td>
                    <td>
                      {row.score} <BandChip band={row.band} />
                    </td>
                    <td>{row.action_label}</td>
                    <td>
                      {row.decision}
                      {row.reviewer ? ` (${row.reviewer})` : ""}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="col">
          {detail && (
            <div className="card" data-testid="claim-detail">
              <div className="section-head">
                <div>
                  <h2>
                    <span className="mono">{detail.id}</span> · {detail.claimant} · {detail.line}
                  </h2>
                  <p className="hint">
                    {detail.injury} ({detail.injury_class}) · {detail.state} · reported {detail.reported_at}
                  </p>
                </div>
                <div className="score-row" style={{ justifyContent: "flex-end" }}>
                  <div style={{ textAlign: "right" }}>
                    <div className="big-score" data-testid="risk-score">
                      {detail.risk.score}
                    </div>
                    <div className="score-label">claim risk / 100</div>
                  </div>
                  <div>
                    <BandChip band={detail.risk.band} />
                    <div className="score-label" style={{ marginTop: 4 }}>
                      {detail.risk.action_label}
                    </div>
                  </div>
                </div>
              </div>

              <div className="kv" style={{ marginTop: 12 }}>
                <div>
                  <span>Projected medical</span>
                  <strong>{money(detail.projected_medical)}</strong>
                </div>
                <div>
                  <span>Billed so far</span>
                  <strong>{money(detail.medical_billed)}</strong>
                </div>
                <div>
                  <span>Expected lost days</span>
                  <strong>{detail.expected_lost_days}</strong>
                </div>
                <div>
                  <span>Lost days so far</span>
                  <strong>{detail.lost_days}</strong>
                </div>
                <div>
                  <span>Surgery recommended</span>
                  <strong>{detail.surgery_recommended ? "yes" : "no"}</strong>
                </div>
                <div>
                  <span>Attorney represented</span>
                  <strong>{detail.attorney_represented ? "yes" : "no"}</strong>
                </div>
                <div>
                  <span>Prior claims</span>
                  <strong>{detail.prior_claims}</strong>
                </div>
                <div>
                  <span>Treatment gap</span>
                  <strong>{detail.treatment_gap_days} days</strong>
                </div>
                <div>
                  <span>Comorbidities</span>
                  <strong>{detail.comorbidities.length ? detail.comorbidities.join(", ") : "none"}</strong>
                </div>
                <div>
                  <span>Weekly wage</span>
                  <strong>{money(detail.weekly_wage)}</strong>
                </div>
              </div>

              <h3>Intake note (PII masked)</h3>
              <p className="note" data-testid="redacted-note">
                {detail.note_redacted}
              </p>

              <h3>Risk drivers — code sums the points</h3>
              <DriverTable risk={detail.risk} />

              <h3>2. Note reader — model signals are accepted only with a verbatim quote</h3>
              <ExtractionPanel
                extraction={extraction ?? detail.extraction}
                busy={noteBusy}
                onRead={readNote}
              />

              <h3>4. Adjuster decision — recorded in the hash-chained audit log</h3>
              <div className="button-row" style={{ marginTop: 4 }}>
                <label className="small">
                  Override action:{" "}
                  <select value={decisionAction} onChange={(event) => setDecisionAction(event.target.value)} data-testid="action-select">
                    {actionOptions.map(([code, label]) => (
                      <option key={code} value={code}>
                        {label}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="small">
                  Reviewer:{" "}
                  <input type="text" value={reviewer} onChange={(event) => setReviewer(event.target.value)} style={{ width: 120 }} />
                </label>
                <label className="small">
                  Note:{" "}
                  <input
                    type="text"
                    value={decisionNote}
                    onChange={(event) => setDecisionNote(event.target.value)}
                    placeholder="optional"
                    style={{ width: 170 }}
                  />
                </label>
              </div>
              <div className="button-row">
                <button className="primary" onClick={() => saveDecision("confirm")} data-testid="confirm-action">
                  Confirm recommended ({actions[recommended] ?? recommended})
                </button>
                <button onClick={() => saveDecision("override")} data-testid="override-action">
                  Save override
                </button>
              </div>
              {decisionMessage && (
                <div className="banner ok" data-testid="decision-message">
                  {decisionMessage}
                </div>
              )}
              {detail.decision && (
                <div className="small" style={{ marginTop: 8 }} data-testid="decision-record">
                  Latest decision: <strong>{detail.decision.decision}</strong> → {detail.decision.action_label} by{" "}
                  {detail.decision.reviewer} at {detail.decision.at}
                  {detail.decision.note ? ` — ${detail.decision.note}` : ""}
                </div>
              )}
            </div>
          )}

          <IntegrationPanel job={job} message={integrationMessage} busy={integrationBusy} onStart={startIntegration} />

          <div className="grid-2">
            <div className="card" data-testid="audit-card">
              <div className="section-head">
                <div>
                  <h2>Audit log</h2>
                  <p className="hint">Append-only, hash-chained: each entry includes the previous entry&apos;s hash.</p>
                </div>
                <span className={`band ${audit.verified ? "low" : "high"}`} data-testid="audit-verified">
                  {audit.verified ? "chain verified" : "chain broken"}
                </span>
              </div>
              <div className="small" style={{ marginTop: 8 }}>
                {latestAudit.map((entry) => (
                  <div key={entry.seq} style={{ borderBottom: "1px dashed var(--line)", padding: "3px 0" }}>
                    <span className="mono">#{entry.seq}</span> <strong>{entry.kind}</strong> · {entry.at}
                  </div>
                ))}
              </div>
            </div>
            <div className="card" data-testid="checks-card">
              <div className="section-head">
                <div>
                  <h2>5. Run checks</h2>
                  <p className="hint">Quote guard, PII masking, deterministic scoring, idempotent feed job, dead-letter and audit chain.</p>
                </div>
                <button onClick={runChecks} disabled={evalBusy} data-testid="run-checks">
                  {evalBusy ? "Running..." : "Run checks"}
                </button>
              </div>
              {evalReport && (
                <div className="checks" data-testid="eval-report">
                  <div className="small">
                    {evalReport.passed} passed, {evalReport.failed} failed
                  </div>
                  {evalReport.checks.map((check) => (
                    <div className={`check ${check.ok ? "pass" : "fail"}`} key={check.name}>
                      <span className="mark">{check.ok ? "PASS" : "FAIL"}</span>
                      <span>
                        <strong className="mono">{check.name}</strong> — {check.detail}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </main>
  );
}
