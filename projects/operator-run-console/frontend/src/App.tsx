import { useEffect, useMemo, useState } from "react";
import type { Case, EvalReport, RunEvent } from "./types";
import { useRun } from "./useRun";

const money = (n: number) => `$${n.toFixed(2)}`;

function Fields({ data }: { data: Record<string, unknown> }) {
  return (
    <dl className="fields">
      {Object.entries(data).map(([k, v]) => (
        <div key={k}>
          <dt>{k}</dt>
          <dd>{String(v)}</dd>
        </div>
      ))}
    </dl>
  );
}

function Step({ ev }: { ev: RunEvent }) {
  const d = ev.detail ?? {};
  let body: JSX.Element | null = null;
  switch (ev.type) {
    case "open_case":
    case "read_transaction":
      body = (
        <>
          <p className="tool">tool: {d.tool}</p>
          <Fields data={d.screen} />
        </>
      );
      break;
    case "redact":
      body = (
        <>
          <p className="muted">Before (stays on the server):</p>
          <p className="quote">{d.before}</p>
          <p className="muted">After (the only text a model may see):</p>
          <p className="quote redacted">{d.after}</p>
        </>
      );
      break;
    case "retrieve":
      body = (
        <ul className="hits">
          {d.hits.map((h: any) => (
            <li key={h.id}>
              <b>{h.id}</b> {h.title} <span className="muted">score {h.score}</span>
              <br />
              <span className="muted">{h.text}</span>
            </li>
          ))}
        </ul>
      );
      break;
    case "decide":
      body = (
        <p>
          <span className={`verdict v-${d.verdict}`}>{d.verdict}</span> cites{" "}
          {d.cites.map((c: string) => <b key={c}>{c} </b>)}
          <br />
          <span className="muted">{d.reason} Decided by rules, not by the model.</span>
        </p>
      );
      break;
    case "approval_required":
      body = <p>Needs a human: {d.why}</p>;
      break;
    case "approval":
      body = <p>Human decision: <b>{d.decision}</b></p>;
      break;
    case "draft_note":
      body = (
        <>
          <p>
            <span className={`tier t-${d.source}`}>
              {d.source === "model" ? `written by ${d.model || "model"} (${d.tier})` : "template note"}
            </span>{" "}
            {d.label && <span className="muted">{d.label}</span>}
          </p>
          {d.check && <p className="warn">{d.check}</p>}
          {d.rejected_draft && <p className="quote rejected">Rejected draft: {d.rejected_draft}</p>}
          <p className="quote">{d.note}</p>
          <p className="muted">Prompt sent: {d.prompt}</p>
        </>
      );
      break;
    case "execute":
      body = (
        <p>
          {d.action} {d.amount ? money(d.amount) : ""} <span className="muted">(simulated screen)</span>
        </p>
      );
      break;
    case "draft_start":
      body = <p className="muted">{d.note}</p>;
      break;
    case "stopped":
      body = <p className="warn">{d.reason}</p>;
      break;
  }
  return (
    <li className="step">
      <header>
        <span className={`actor a-${ev.actor}`}>{ev.actor}</span>
        <b>{ev.type.replace("_", " ")}</b>
        <code>#{ev.seq} {ev.hash}</code>
      </header>
      {body}
    </li>
  );
}

function EvalPanel({ report }: { report: EvalReport | null }) {
  if (!report) return null;
  return (
    <section className="panel" id="eval">
      <h2>Eval ({report.n} labelled disputes, no model involved)</h2>
      <table>
        <tbody>
          {Object.entries(report.per_class).map(([k, v]) => (
            <tr key={k}>
              <td>{k.replace("_", " ")}</td>
              <td>{v.n} cases</td>
              <td>{(v.accuracy * 100).toFixed(0)}% correct verdict</td>
            </tr>
          ))}
          <tr>
            <td>all</td>
            <td>citations</td>
            <td>{(report.citation_recall * 100).toFixed(0)}% recall</td>
          </tr>
          <tr>
            <td>all</td>
            <td>retrieval (decisive policy in top 3)</td>
            <td>{(report.retrieval_recall * 100).toFixed(0)}% recall</td>
          </tr>
          <tr>
            <td>all</td>
            <td>approval gate</td>
            <td>{(report.approval_gate_accuracy * 100).toFixed(0)}% correct</td>
          </tr>
        </tbody>
      </table>
    </section>
  );
}

export default function App() {
  const [cases, setCases] = useState<Case[]>([]);
  const [report, setReport] = useState<EvalReport | null>(null);
  const [current, setCurrent] = useState<string>("");
  const [verified, setVerified] = useState<string>("");
  const { events, status, start, decide } = useRun();

  useEffect(() => {
    fetch("/api/cases").then((r) => r.json()).then(setCases);
    fetch("/api/eval").then((r) => r.json()).then(setReport);
  }, []);

  const done = events.find((e) => e.type === "done");
  const steps = useMemo(() => events.filter((e) => e.type !== "done"), [events]);
  const gate = events.find((e) => e.type === "approval_required");

  const run = (id: string) => {
    setCurrent(id);
    setVerified("");
    start(id);
  };

  const verify = async (tamper: boolean) => {
    if (!done?.entries) return;
    const entries = structuredClone(done.entries);
    if (tamper && entries.length > 2) entries[2].detail = { ...entries[2].detail, forged: true };
    const r = await fetch("/api/verify", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(entries) });
    const j = await r.json();
    setVerified(j.ok ? "chain intact" : `chain broken at entry ${j.first_bad}`);
  };

  return (
    <main>
      <h1>Operator run console</h1>
      <p className="lead">
        An AI operator works a card-dispute queue for a bank. Pick a case, watch it work live, and
        approve or reject the money it wants to move. All customers and policies are invented.
      </p>
      <div className="grid">
        <section className="panel">
          <h2>Queue</h2>
          <ol className="cases">
            {cases.map((c) => (
              <li key={c.id} className={c.id === current ? "sel" : ""}>
                <button onClick={() => run(c.id)} disabled={status === "running" || status === "awaiting"} data-case={c.id}>
                  <b>{c.id}</b> {money(c.amount)} {c.merchant}
                  <br />
                  <span className="muted">{c.reason.replace("_", " ")}{c.guided ? " · try this" : ""}</span>
                </button>
              </li>
            ))}
          </ol>
        </section>
        <section className="panel wide">
          <h2>
            Live run <span className={`status s-${status}`}>{status}</span>
          </h2>
          {status === "idle" && <p className="muted">Start with D-1001 (simple refund), then D-1003 (needs approval), D-1005 (card block), D-1006 (declined).</p>}
          <ol className="steps">{steps.map((e) => <Step key={e.seq} ev={e} />)}</ol>
          {status === "awaiting" && gate && (
            <div className="approval" id="approval">
              <p><b>Approval needed.</b> {gate.detail?.why} The operator will not move money until you decide.</p>
              <button className="ok" onClick={() => decide("approve")}>Approve</button>
              <button className="no" onClick={() => decide("reject")}>Reject</button>
            </div>
          )}
          {done && (
            <div className="summary" id="summary">
              <p>
                Result: <b>{done.verdict}</b>, {done.executed ? "executed on the simulated screen" : "nothing executed"}.
                Audit head <code>{done.head?.slice(0, 16)}</code> ({done.entries?.length} entries).
              </p>
              <button onClick={() => verify(false)}>Verify audit chain</button>
              <button onClick={() => verify(true)}>Forge entry 2, then verify</button>
              {verified && <span className="verified" id="verified"> {verified}</span>}
            </div>
          )}
        </section>
      </div>
      <EvalPanel report={report} />
      <p className="muted free-model-note">AI answers in this demo are backed by limited free models: a free hosted tier first, then a small CPU model on a shared demo server. When they are busy, the page shows its built-in answer instead.</p>
    </main>
  );
}
