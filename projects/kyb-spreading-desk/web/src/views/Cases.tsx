import { useState } from "react";
import { ok } from "../api";
import { Sub, useApp } from "../ctx";
import type { Detail, Hit, Span, Step } from "../types";
import { Btn, Card, Empty, OutcomeChip, StepDot, Tabs } from "../ui";
import SpreadView, { SourceView } from "./Spread";

const STEP_ORDER = ["entity", "ownership", "screening", "spreading", "policy"];

export default function Cases() {
  const { cases, detail, nav, go } = useApp();
  return (
    <div className="split">
      <aside className="list" aria-label="Cases">
        <h2>Applicants</h2>
        {cases.map((c) => (
          <button key={c.id} className={`case ${nav.caseId === c.id ? "on" : ""}`} onClick={() => go({ caseId: c.id, sub: "overview", line: undefined })} data-testid={`case-${c.id}`}>
            <div className="case-top"><b>{c.name}</b><OutcomeChip o={c.human ? c.human.outcome : c.outcome} small /></div>
            <small>{c.tagline}</small>
            <div className="dots">
              {STEP_ORDER.map((id) => { const s = c.steps.find((x) => x.id === id); return s ? <StepDot key={id} s={s.status} title={`${id}: ${s.status}`} /> : <span key={id} className="dot skip" title={`${id}: off in this workflow`} />; })}
              {c.source === "api" && <span className="tag">API</span>}
            </div>
          </button>
        ))}
      </aside>
      <div className="detail">{detail && detail.summary.id === nav.caseId ? <CaseDetail d={detail} /> : <Empty>Loading the case...</Empty>}</div>
    </div>
  );
}

function CaseDetail({ d }: { d: Detail }) {
  const { nav, go } = useApp();
  const s = d.summary;
  const items: [Sub, string][] = [["overview", "Overview"], ["spread", "Spread"], ["source", "Source document"], ["memo", "Memo"], ["trace", "Trace"], ["audit", "Audit"]];
  return (
    <>
      <div className="case-head">
        <div>
          <h2>{s.name}</h2>
          <p>{s.tagline} · {d.applied.address} · EIN ending {d.applied.ein_last4}</p>
        </div>
        <div className="verdicts">
          <div><small>Code recommends</small><OutcomeChip o={d.result.outcome} /></div>
          {s.human && <div><small>Analyst decided</small><OutcomeChip o={s.human.outcome} /></div>}
        </div>
      </div>
      <Tabs items={items} value={nav.sub} onChange={(v) => go({ sub: v })} label="Case sections" />
      {nav.sub === "overview" && <Overview d={d} />}
      {nav.sub === "spread" && <SpreadView d={d} />}
      {nav.sub === "source" && <SourceView d={d} />}
      {nav.sub === "memo" && <Memo d={d} />}
      {nav.sub === "trace" && <Trace d={d} />}
      {nav.sub === "audit" && <Audit d={d} />}
    </>
  );
}

function Overview({ d }: { d: Detail }) {
  const { boot, setDetail, reload, mark, toast, busy, setBusy } = useApp();
  const r = d.result;
  const [reason, setReason] = useState("");
  const decide = async (outcome: string) => {
    setBusy("decide");
    try { setDetail(await ok<Detail>("POST", `/cases/${d.summary.id}/decision`, { outcome, reason: reason || "analyst review" })); await reload(); toast("Decision recorded, audited and sent as a signed webhook."); }
    catch (e) { toast(String(e)); }
    setBusy("");
  };
  const cfg = boot.config[r.tenant];
  return (
    <>
      {r.reasons.length > 0 && (
        <Card title="Why code did not clear this case">
          <ul className="reasons">{r.reasons.map((x, i) => <li key={i}><span className="rule">{x.rule}</span>{x.text}</li>)}</ul>
        </Card>
      )}
      <div className="steps">
        {STEP_ORDER.map((id) => {
          const st = r.steps.find((x) => x.id === id);
          return st ? <StepCard key={id} st={st} /> : (
            <div key={id} className="step off"><b>{boot.steps[id]}</b><span className="chip muted sm">off</span><p>Not part of the {boot.tenants[r.tenant].name} workflow.</p></div>
          );
        })}
      </div>
      {r.hits.length > 0 && <Screening d={d} hits={r.hits} onDone={() => mark("w3")} />}
      <Card title="Owners">
        <table className="tbl"><thead><tr><th>Owner</th><th className="num">Share</th><th>Type</th><th>Country</th></tr></thead>
          <tbody>{d.owners.map((o) => <tr key={o.name} className={o.pct >= cfg.ubo_pct ? "strong" : ""}><td>{o.name}</td><td className="num">{o.pct}%</td><td>{o.kind}</td><td>{o.country}</td></tr>)}</tbody></table>
        <small className="hint">Owners at or above {cfg.ubo_pct}% are bold: those must be people, and are screened.</small>
      </Card>
      <Card title="Analyst decision" aside={d.summary.human ? <OutcomeChip o={d.summary.human.outcome} /> : null}>
        {d.summary.human ? (
          <p>Decided <b>{d.summary.human.outcome}</b> after code said <b>{d.summary.human.code_said}</b>. Reason on file: "{d.summary.human.reason}". Sent to the webhook as <code>case.decided</code>.</p>
        ) : (
          <div className="row">
            <input aria-label="Reason" value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Reason for the record (required for the audit trail)" />
            <Btn onClick={() => decide("cleared")} disabled={busy === "decide" || reason.trim().length < 3}>Clear this applicant</Btn>
            <Btn kind="danger" onClick={() => decide("rejected")} disabled={busy === "decide" || reason.trim().length < 3}>Reject</Btn>
          </div>
        )}
        <small className="hint">The recommendation is code's. The decision is a person's, and the two are stored side by side.</small>
      </Card>
    </>
  );
}

function StepCard({ st }: { st: Step }) {
  const [open, setOpen] = useState(st.status !== "pass");
  return (
    <div className={`step s-${st.status}`}>
      <div className="step-h"><b>{st.name}</b><span className={`chip sm ${st.status === "pass" ? "good" : st.status === "review" ? "warn" : st.status === "fail" ? "bad" : "hold"}`}>{st.status}</span></div>
      <p>{st.summary}</p>
      <button className="link" onClick={() => setOpen(!open)}>{open ? "hide checks" : `${st.checks.length} checks`}</button>
      {open && (
        <ul className="checks">
          {st.checks.map((c) => (
            <li key={c.rule} className={c.ok ? "ok" : "no"}><span aria-hidden>{c.ok ? "✓" : "✗"}</span><div>{c.label}{!c.ok && <small>{c.detail}</small>}</div></li>
          ))}
        </ul>
      )}
      <small className="ms">{st.ms} ms</small>
    </div>
  );
}

function Screening({ d, hits, onDone }: { d: Detail; hits: Hit[]; onDone: () => void }) {
  const { setDetail, reload, toast } = useApp();
  const [reasons, setReasons] = useState<Record<string, string>>({});
  const send = async (h: Hit, decision: string) => {
    const key = `${h.owner}|${h.watch_id}`;
    try {
      setDetail(await ok<Detail>("POST", `/cases/${d.summary.id}/screening`, { owner: h.owner, watch_id: h.watch_id, decision, reason: reasons[key] || "" }));
      await reload(); onDone(); toast(decision === "confirmed" ? "Match confirmed: the case is rejected." : "Marked as a false positive: the case re-ran and the hold lifted.");
    } catch (e) { toast(String(e)); }
  };
  return (
    <Card title="Possible screening matches" aside={<small>{hits.length} to look at</small>}>
      {hits.map((h) => {
        const key = `${h.owner}|${h.watch_id}`;
        return (
          <div key={key} className="hit">
            <div><b>{h.owner}</b> ({h.pct}% owner) resembles <b>{h.watch_name}</b> <small>({h.list}, {h.watch_id})</small><span className="score">similarity {h.score.toFixed(2)}</span></div>
            {h.disposition ? (
              <p className="disp">Disposition: <b>{h.disposition.decision === "false_positive" ? "false positive" : "confirmed match"}</b>. Reason: "{h.disposition.reason}"</p>
            ) : (
              <div className="row">
                <input aria-label={`Reason for ${h.owner}`} placeholder="What you checked (date of birth, address, ...)" value={reasons[key] ?? ""} onChange={(e) => setReasons({ ...reasons, [key]: e.target.value })} />
                <Btn onClick={() => send(h, "false_positive")} disabled={(reasons[key] ?? "").trim().length < 3} testid="fp">Not the same person</Btn>
                <Btn kind="danger" onClick={() => send(h, "confirmed")} disabled={(reasons[key] ?? "").trim().length < 3}>Confirmed match</Btn>
              </div>
            )}
          </div>
        );
      })}
    </Card>
  );
}

function Memo({ d }: { d: Detail }) {
  const { boot, setDetail, toast, busy, setBusy } = useApp();
  const m = d.memo;
  const run = async (use_model: boolean) => {
    setBusy("memo");
    try { setDetail(await ok<Detail>("POST", `/cases/${d.summary.id}/memo`, { use_model })); } catch (e) { toast(String(e)); }
    setBusy("");
  };
  const facts = new Map(d.facts.map((f) => [f.id, f]));
  const parts = m.text.split(/(\[F\d+\])/g);
  return (
    <>
      <Card title="Underwriting memo" aside={<span className={`chip sm ${m.source === "model" ? "hold" : "muted"}`}>{m.source === "model" ? "drafted by the model" : "written by code"}</span>}>
        <p className="memo">{parts.map((p, i) => { const mm = /^\[(F\d+)\]$/.exec(p); return mm ? <sup key={i} className="cite" title={facts.get(mm[1])?.display}>{mm[1]}</sup> : <span key={i}>{p}</span>; })}</p>
        <p className="hint"><b>Grounding check:</b> {m.note}</p>
        <div className="row">
          <Btn onClick={() => run(false)} disabled={busy === "memo"}>Write from the facts (code)</Btn>
          <Btn kind="primary" onClick={() => run(true)} disabled={busy === "memo"}>{busy === "memo" ? "Asking the model..." : boot.model ? "Draft with the model" : "Draft with the model (none configured here)"}</Btn>
        </div>
        <small className="hint">A model draft is shown only if every number in it appears in the facts, every sentence cites one and it judges nothing. Otherwise the code-written memo stays and the reason is on this page.</small>
      </Card>
      <Card title="Facts the memo may use">
        <table className="tbl"><tbody>{d.facts.map((f) => <tr key={f.id}><td><span className="cite-b">{f.id}</span></td><td>{f.label}</td><td>{f.display}</td></tr>)}</tbody></table>
      </Card>
    </>
  );
}

function Trace({ d }: { d: Detail }) {
  const spans: Span[] = d.result.spans;
  const total = spans.reduce((a, s) => a + s.ms, 0) || 1;
  let at = 0;
  return (
    <Card title={`Trace of run ${d.result.run_id}`} aside={<small>{d.result.why} · {d.result.total_ms} ms of compute</small>}>
      <div className="wf">
        {spans.map((s, i) => {
          const left = (at / total) * 100;
          at += s.ms;
          const attempt = (s.attrs as { attempt?: number }).attempt;
          return (
            <div className="wf-row" key={i}>
              <span className="wf-l">{s.step}{attempt ? ` · try ${attempt}` : ""}</span>
              <span className="wf-track"><span className={`wf-bar ${s.kind === "compute" ? "c" : "v"} ${["ok", "pass", "review", "hold", "fail", "degraded"].includes(s.status) ? "" : "x"}`} style={{ left: `${left}%`, width: `${Math.max(1.5, (s.ms / total) * 100)}%` }} /></span>
              <span className="wf-ms">{s.ms} ms <i>{s.status}</i></span>
            </div>
          );
        })}
      </div>
      <p className="hint">Solid bars are measured on this server. Hatched bars are vendor calls whose latency is simulated (the registry and screening vendors are fixtures); failed attempts show the timeout and retry. Aggregates are on the Engineering tab.</p>
    </Card>
  );
}

function Audit({ d }: { d: Detail }) {
  return (
    <Card title="Audit trail" aside={<small>newest first</small>}>
      {d.audit.length === 0 ? <Empty>Nothing yet.</Empty> : (
        <table className="tbl"><thead><tr><th>Time (UTC)</th><th>Who</th><th>What</th><th>Detail</th></tr></thead>
          <tbody>{d.audit.map((a, i) => <tr key={i}><td>{a.at}</td><td>{a.actor}</td><td><code>{a.action}</code></td><td>{a.detail}</td></tr>)}</tbody></table>
      )}
    </Card>
  );
}
