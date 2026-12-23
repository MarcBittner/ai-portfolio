import { useCallback, useEffect, useState } from "react";
import { call } from "./api";
import type { Evals, Line, Me, Run } from "./types";
import { argsText, summary } from "./view";

const Lines = ({ lines }: { lines: Line[] }) => (
  <ul className="lines">
    {lines.map((l) => (
      <li key={l.id}><small>{l.id} · {l.day} · {l.source}</small><span>{l.text}</span></li>
    ))}
  </ul>
);

export function App() {
  const [user, setUser] = useState("rivera");
  const [me, setMe] = useState<Me>();
  const [patient, setPatient] = useState("p1");
  const [run, setRun] = useState<Run>();
  const [evals, setEvals] = useState<Evals>();
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async (as: string) => setMe(await call<Me>("/api/me", as)), []);

  const act = async (work: () => Promise<unknown>) => {
    setError("");
    setBusy(true);
    try {
      await work();
    } catch (e) {
      setError((e as Error).message);
    }
    try {
      await load(user);
    } catch (e) {
      setError((e as Error).message);
    }
    setBusy(false);
  };

  useEffect(() => {
    load(user).then(() => setError(""), (e: Error) => setError(e.message));
  }, [user, load]);

  if (!me) return <main>{error || "Loading charts…"}</main>;
  const current = me.patients.find((p) => p.id === patient) ?? me.patients[0];

  const start = (planner: string) => act(async () => setRun(await call<Run>("/api/run", user, { patient: current.id, planner })));
  const decide = (condition: string, accept: boolean) =>
    act(async () => {
      setRun(await call<Run>("/api/decide", user, { patient: current.id, condition, accept, reason: accept ? "" : reason }));
      setReason("");
    });

  return (
    <main>
      <header>
        <div>
          <h1>Undocumented chronic conditions</h1>
          <p>Before the visit, an agent reads the chart, shows the evidence for anything missing from the problem list, and waits for a physician. All patients are invented.</p>
        </div>
        <label>Signed in as
          <select value={user} onChange={(e) => { setUser(e.target.value); setRun(undefined); setMe(undefined); setEvals(undefined); }}>
            {Object.entries(me.users).map(([id, u]) => <option key={id} value={id}>{u.name} ({u.role}, {u.practice})</option>)}
          </select>
        </label>
      </header>
      {error && <p role="alert">{error}</p>}

      <section className="visits" aria-label="Today's visits">
        {me.patients.map((p) => (
          <button key={p.id} className={`card${p.id === current.id ? " selected" : ""}`} onClick={() => { setPatient(p.id); setRun(undefined); }}>
            <strong>{p.name}</strong>
            <span>{p.age} · {p.visit}</span>
            <small>Problem list: {p.problems.join(", ") || "empty"}</small>
          </button>
        ))}
      </section>

      <p className="actions">
        <button disabled={busy} onClick={() => start("rules")}>Find missing conditions</button>
        <button disabled={busy} className="quiet" onClick={() => start("model")}>Let a live model choose the calls</button>
        <button disabled={busy} className="quiet" onClick={() => start("careless")}>Run a careless agent</button>
        <button disabled={busy} className="quiet" onClick={() => act(async () => { await call("/api/reset", user, {}); setRun(undefined); setEvals(undefined); })}>Reset</button>
      </p>

      {run && (
        <>
          <p className="summary" role="status">{summary(run)} Planner: {run.planner}.</p>
          {run.note && <p className="note">{run.note}</p>}
          {run.proposals.map((p) => (
            <section key={p.condition} className="panel">
              <h2>{p.name} <code>{p.code}</code> <span className={`badge ${p.status}`}>{p.status}</span></h2>
              <p>{p.why}</p>
              <Lines lines={p.evidence} />
              {p.status === "waiting" && (
                <p className="actions">
                  <button disabled={busy} onClick={() => decide(p.condition, true)}>Accept</button>
                  <input aria-label="Reason for rejecting" placeholder="Reason for rejecting" value={reason} onChange={(e) => setReason(e.target.value)} />
                  <button disabled={busy} className="quiet" onClick={() => decide(p.condition, false)}>Reject</button>
                </p>
              )}
            </section>
          ))}
          {run.skipped.length > 0 && (
            <details className="panel">
              <summary>Looked at and not suggested ({run.skipped.length})</summary>
              {run.skipped.map((s) => (
                <div key={s.name}><h3>{s.name}: {s.why}</h3><Lines lines={s.evidence} /></div>
              ))}
            </details>
          )}
          <details className="panel" open={run.steps.some((s) => !s.ok)}>
            <summary>Tool calls ({run.steps.length})</summary>
            <div className="scroll">
              <table>
                <thead><tr><th>#</th><th>Tool</th><th>Arguments</th><th>Result</th></tr></thead>
                <tbody>
                  {run.steps.map((s) => (
                    <tr key={s.n} className={s.ok ? "" : "refused"}>
                      <td>{s.n}</td><td>{s.tool}</td><td>{argsText(s.args)}</td><td>{s.ok ? s.note : `Refused: ${s.note}`}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
          <details className="panel">
            <summary>What the planner could see ({run.context_chars} of {run.context_budget} characters)</summary>
            <p>Names, record numbers, birth dates and phone numbers are removed first.</p>
            <Lines lines={run.context} />
          </details>
        </>
      )}

      {me.tasks.length > 0 && (
        <section className="panel">
          <h2>Follow-up tasks</h2>
          <ul>{me.tasks.map((t, i) => <li key={i}><strong>{t.patient}</strong>: {t.task} (approved by {t.by})</li>)}</ul>
        </section>
      )}

      <section className="panel">
        <h2>Release check</h2>
        <p>Runs the agent on every labelled patient. Your accepts and rejects change the labels.</p>
        <button disabled={busy} onClick={() => act(async () => setEvals(await call<Evals>("/api/evals", user)))}>Run the release check</button>
        {evals && (
          <>
            <p className="summary">{evals.release ? "Passes" : "Blocked"}: {evals.correct} correct, {evals.wrong} wrong, {evals.missed} missed.</p>
            <div className="scroll">
              <table>
                <thead><tr><th>Patient</th><th>What it tests</th><th>Expected</th><th>Got</th><th>Calls</th><th>Characters read</th><th>Result</th></tr></thead>
                <tbody>
                  {evals.cases.map((c) => (
                    <tr key={c.patient} className={c.passed ? "" : "refused"}>
                      <td>{c.patient}</td><td>{c.tests}</td><td>{c.expected.join(", ") || "none"}</td><td>{c.got.join(", ") || "none"}</td>
                      <td>{c.calls}</td><td>{c.context_chars}</td><td>{c.passed ? "pass" : "fail"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </section>

      <section className="panel">
        <h2>Audit log</h2>
        <ul>{me.audit.map((a, i) => <li key={i}>{a}</li>)}</ul>
      </section>
      <footer>
        {me.practice}. Ingested {me.ingest.documents} documents and {me.ingest.lab_rows} lab rows into {me.ingest.lines} searchable lines, {me.ingest.duplicates_dropped} duplicate dropped. Not medical advice.
      </footer>
    </main>
  );
}
