import { useCallback, useEffect, useReducer, useState } from "react";
import * as api from "./api";
import { wordDiff } from "./diff";
import type { Desk, Fact, Suggestion } from "./types";

interface State { desk: Desk | null; busy: string; error: string; notice: string }
type Action =
  | { type: "loaded"; desk: Desk }
  | { type: "busy"; what: string }
  | { type: "error"; message: string }
  | { type: "notice"; message: string };

function reducer(s: State, a: Action): State {
  switch (a.type) {
    case "loaded": return { ...s, desk: a.desk, busy: "", error: "" };
    case "busy": return { ...s, busy: a.what, error: "", notice: "" };
    case "error": return { ...s, busy: "", error: a.message };
    case "notice": return { ...s, notice: a.message };
  }
}

function Diff({ s }: { s: Suggestion }) {
  return (
    <p className="diff">
      {wordDiff(s.before, s.draft).map((p, i) => (
        <span key={i} className={p.kind}>{p.text}</span>
      ))}
    </p>
  );
}

function FactRow({ f, onSave, disabled }: { f: Fact; onSave: (v: string) => void; disabled: boolean }) {
  const [v, setV] = useState(f.currentValue);
  useEffect(() => setV(f.currentValue), [f.currentValue]);
  return (
    <li>
      <label htmlFor={`fact-${f.key}`}>{f.label}</label>
      <input id={`fact-${f.key}`} value={v} maxLength={40} onChange={(e) => setV(e.target.value)} />
      <button disabled={disabled || v.trim() === "" || v === f.currentValue} onClick={() => onSave(v)}>
        Save and rescan
      </button>
    </li>
  );
}

export function App() {
  const [st, dispatch] = useReducer(reducer, { desk: null, busy: "", error: "", notice: "" });

  const refresh = useCallback(async () => {
    try { dispatch({ type: "loaded", desk: await api.loadDesk() }); }
    catch (e) { dispatch({ type: "error", message: String(e) }); }
  }, []);
  useEffect(() => { void refresh(); }, [refresh]);

  const act = (what: string, fn: () => Promise<unknown>, done?: string) => async () => {
    dispatch({ type: "busy", what });
    try {
      await fn();
      await refresh();
      if (done) dispatch({ type: "notice", message: done });
    } catch (e) { dispatch({ type: "error", message: String(e).replace("Error: ", "") }); }
  };

  const d = st.desk;
  if (!d) return <main><p>{st.error || "Loading..."}</p></main>;
  const maxPending = Math.max(1, ...d.courses.map((c) => c.pending));
  const disabled = st.busy !== "";

  return (
    <main>
      <header>
        <h1>Course content drift review desk</h1>
        <p className="lead">
          Training lessons and roleplays keep teaching last quarter's price, trial and policy.
          This desk finds each stale claim, drafts the corrected sentence, and holds it for a
          person to approve before any lesson changes.
        </p>
        <ol className="steps">
          <li><b>1.</b> Press <em>Scan lessons</em>.</li>
          <li><b>2.</b> Open a suggestion; optionally <em>Draft with a model</em>; approve or reject.</li>
          <li><b>3.</b> Change a fact below (price to 69) and watch the lessons you already fixed come back.</li>
        </ol>
        <div className="bar">
          <button className="primary" disabled={disabled} onClick={act("scan", api.runScan, "Scan finished.")}>
            Scan lessons
          </button>
          <button disabled={disabled} onClick={act("reset", api.resetDemo, "Demo data reset.")}>Reset demo</button>
          {st.busy && <span className="muted">Working: {st.busy}...</span>}
          {st.notice && <span className="ok">{st.notice}</span>}
          {st.error && <span className="err" role="alert">{st.error}</span>}
        </div>
      </header>

      <section aria-label="Current facts">
        <h2>Current product facts</h2>
        <ul className="facts">
          {d.facts.map((f) => (
            <FactRow key={f.id} f={f} disabled={disabled}
              onSave={(v) => void act("rescan", () => api.setFact(f.id, v), `${f.label} saved; lessons rescanned.`)()} />
          ))}
        </ul>
      </section>

      <section aria-label="Review queue">
        <h2>Review queue <span className="count">{d.suggestions.length} pending</span></h2>
        {d.suggestions.length === 0 && <p className="muted">Nothing waiting. Scan, or change a fact above.</p>}
        {d.suggestions.map((s) => (
          <article key={s.id} className="card" data-testid="suggestion">
            <div className="meta">
              {s.courseTitle} / {s.lessonTitle} <span className="tag">{s.kind}</span>
              <span className="tag">{s.factLabel}: {s.foundValue} to {s.newValue}</span>
            </div>
            <Diff s={s} />
            <div className="muted small">{s.draftLabel}</div>
            <div className="row">
              <button disabled={disabled} onClick={act("polish", () => api.polish(s.id))}>Draft with a model</button>
              <button className="primary" disabled={disabled} onClick={act("approve", () => api.decide(s.id, true), "Approved: the lesson text is updated.")}>Approve</button>
              <button disabled={disabled} onClick={act("reject", () => api.decide(s.id, false), "Rejected: the lesson is unchanged.")}>Reject</button>
            </div>
          </article>
        ))}
      </section>

      <section aria-label="Courses">
        <h2>Courses</h2>
        {d.courses.map((c) => (
          <div key={c.id} className="course">
            <div className="bar-line">
              <h3>{c.title}</h3>
              <div className="meter" title={`${c.pending} stale claims`}>
                <div style={{ width: `${(c.pending / maxPending) * 100}%` }} />
              </div>
              <span className="muted small">{c.pending} stale</span>
            </div>
            {c.lessons.map((l) => (
              <details key={l.id}>
                <summary>{l.title} <span className="tag">{l.kind}</span>{l.pending > 0 && <span className="tag warn">{l.pending} stale</span>}</summary>
                <pre>{l.body}</pre>
              </details>
            ))}
          </div>
        ))}
      </section>

      <section aria-label="Activity">
        <h2>Activity</h2>
        <div className="two">
          <div>
            <h3>Decisions</h3>
            {d.audit.length === 0 && <p className="muted">None yet.</p>}
            <ul className="plain">{d.audit.map((a) => <li key={a.id}><b>{a.action}</b> {a.lessonTitle}</li>)}</ul>
          </div>
          <div>
            <h3>Background jobs</h3>
            {d.jobs.length === 0 && <p className="muted">None yet.</p>}
            <ul className="plain">{d.jobs.map((j) => <li key={j.id}>#{j.id} {j.kind}: <b>{j.status}</b> <span className="muted small">{j.result}</span></li>)}</ul>
          </div>
        </div>
      </section>
    </main>
  );
}
