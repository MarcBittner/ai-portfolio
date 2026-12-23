import { useCallback, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { ErrorSummary, Field, STEPS, fieldLabel, stepOf } from "./form.jsx";

const STATUS = { draft: "Draft", submitted: "Waiting for review", evidence_requested: "More evidence needed", approved: "Approved" };

async function api(path, method = "GET", body) {
  const res = await fetch(`/api${path}`, { method, headers: { "Content-Type": "application/json" }, body: body && JSON.stringify(body) });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw Object.assign(new Error(data.error || `Request failed (${res.status}).`), { data });
  return data;
}

const sample = () => {
  const years = (n) => new Date(new Date().setFullYear(new Date().getFullYear() - n)).toISOString().slice(0, 10);
  return {
    about: { full_name: "Noor Sample", date_of_birth: "1991-09-03", email: "noor@example.com" },
    residence: { basis: "general", resident_since: years(4), long_trip: "no" },
  };
};

function Applicant() {
  const [app, setApp] = useState(null);
  const [answers, setAnswers] = useState({});
  const [step, setStep] = useState(0);
  const [errors, setErrors] = useState([]);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const heading = useRef(null);
  const summary = useRef(null);
  const moved = useRef(false);

  const load = (a) => { setApp(a); setAnswers(a.answers); };
  useEffect(() => { api("/applications").then((list) => list[0] && load(list[0])).catch((e) => setNote(e.message)); }, []);
  useEffect(() => { if (moved.current) heading.current?.focus(); }, [step, app?.status]);
  useEffect(() => { if (errors.length) summary.current?.focus(); }, [errors]);

  const run = async (work) => {
    setBusy(true); setNote("");
    try { await work(); } catch (e) { setNote(e.message); if (e.data?.errors) setErrors(e.data.errors); } finally { setBusy(false); }
  };

  const start = () => run(async () => { load(await api("/applications", "POST", {})); setStep(0); setErrors([]); moved.current = true; });

  const current = STEPS[step];
  const save = (event) => {
    event.preventDefault();
    run(async () => {
      moved.current = true;
      const values = Object.fromEntries(current.fields.map((f) => [f.name, answers[f.name] ?? (f.type === "checks" ? [] : "")]));
      const saved = await api(`/applications/${app.id}`, "PATCH", { step: current.id, answers: values, lock_version: app.lock_version });
      load(saved);
      setErrors(saved.step_errors);
      if (saved.step_errors.length) return;
      if (step < STEPS.length - 1) { setStep(step + 1); setNote("Saved."); }
      else load(await api(`/applications/${app.id}/submit`, "POST", {}));
    });
  };

  if (!app) {
    return (
      <section className="card">
        <h2>Apply in three short steps</h2>
        <p>Each step is saved as you go. The server checks every answer and says what to fix in plain words.</p>
        <ul>
          <li>Keyboard and screen reader friendly: labelled questions, an error list that links to each one.</li>
          <li>Officers can ask for one missing document, and the applicant answers it here.</li>
          <li>The officer view counts which questions people fail most.</li>
        </ul>
        <button onClick={start} disabled={busy}>Start application</button>
        <p role="status">{note}</p>
      </section>
    );
  }

  if (app.status !== "draft") {
    const wanted = app.evidence_request && app.required_documents.find((d) => d.key === app.evidence_request.document);
    return (
      <section className="card">
        <h2 ref={heading} tabIndex={-1}>{STATUS[app.status]}</h2>
        <p>Receipt number <strong>{app.receipt_number}</strong></p>
        {wanted && (
          <div className="errors">
            <h3>An officer asked for one more thing</h3>
            <p><strong>{wanted.label}</strong></p>
            <p>{app.evidence_request.note}</p>
            <button onClick={() => run(async () => load(await api(`/applications/${app.id}/provide_evidence`, "POST", {})))} disabled={busy}>I have added it</button>
          </div>
        )}
        <p role="status">{note}</p>
        <button className="secondary" onClick={start}>Start another application</button>
      </section>
    );
  }

  const byField = Object.fromEntries(errors.map((e) => [e.field, e.message]));
  return (
    <section className="card">
      <ol className="steps" aria-label="Progress">
        {STEPS.map((s, i) => (
          <li key={s.id} aria-current={i === step ? "step" : undefined}>
            <button type="button" className="link" onClick={() => { setStep(i); setErrors([]); setNote(""); moved.current = true; }}>{i + 1}. {s.title}</button>
          </li>
        ))}
      </ol>
      <h2 ref={heading} tabIndex={-1}>Step {step + 1} of {STEPS.length}: {current.title}</h2>
      <p className="hint">Receipt number {app.receipt_number}</p>
      <ErrorSummary errors={errors} innerRef={summary} />
      <form onSubmit={save} noValidate>
        {current.fields.filter((f) => !f.when || f.when(answers)).map((f) => (
          <Field key={f.name} field={f} value={answers[f.name]} error={byField[f.name]} documents={app.required_documents}
            onChange={(name, value) => setAnswers((a) => ({ ...a, [name]: value }))} />
        ))}
        <div className="row">
          {step > 0 && <button type="button" className="secondary" onClick={() => { setStep(step - 1); setErrors([]); moved.current = true; }}>Back</button>}
          <button type="submit" disabled={busy}>{step === STEPS.length - 1 ? "Submit application" : "Save and continue"}</button>
          {current.id !== "documents" && <button type="button" className="secondary" onClick={() => setAnswers((a) => ({ ...a, ...sample()[current.id] }))}>Fill sample answers</button>}
        </div>
      </form>
      <p role="status">{note}</p>
      {errors.some((e) => stepOf(e.field) !== step) && <p>Some fixes are on an earlier step. Use the step names above to go back.</p>}
    </section>
  );
}

function Officer() {
  const [list, setList] = useState([]);
  const [open, setOpen] = useState(null);
  const [insights, setInsights] = useState(null);
  const [document_, setDocument] = useState("");
  const [text, setText] = useState("");
  const [note, setNote] = useState("");

  const refresh = useCallback(async () => {
    setList(await api("/applications"));
    setInsights(await api("/insights"));
  }, []);
  useEffect(() => { refresh().catch((e) => setNote(e.message)); }, [refresh]);

  const run = async (work, done) => {
    setNote("");
    try { setOpen(await work()); await refresh(); if (done) setNote(done); } catch (e) { setNote(e.message); }
  };
  const view = (id) => { setText(""); setDocument(""); run(() => api(`/applications/${id}`)); };

  return (
    <>
      <section className="card">
        <h2>Review queue</h2>
        <div className="scroll">
          <table>
            <thead><tr><th scope="col">Receipt</th><th scope="col">Applicant</th><th scope="col">Status</th><th scope="col">Check</th></tr></thead>
            <tbody>
              {list.map((a) => (
                <tr key={a.id}>
                  <td><button className="link" onClick={() => view(a.id)}>{a.receipt_number}</button></td>
                  <td>{a.answers.full_name}</td>
                  <td><span className={`tag ${a.status}`}>{STATUS[a.status]}</span></td>
                  <td>{a.flags.join(", ") || "Nothing flagged"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <p role="status">{note}</p>
      {open && (
        <section className="card">
          <h2>{open.answers.full_name}, {open.receipt_number}</h2>
          <p><span className={`tag ${open.status}`}>{STATUS[open.status]}</span> Earliest filing date {open.earliest_filing_date}</p>
          {open.answers.long_trip === "yes" && <p><strong>Trip:</strong> {open.answers.trip_explanation}</p>}
          <ul>{open.required_documents.map((d) => <li key={d.key}>{(open.answers.documents ?? []).includes(d.key) ? "Included" : "Missing"}: {d.label}</li>)}</ul>
          {open.status === "submitted" && (
            <form onSubmit={(e) => { e.preventDefault(); run(() => api(`/applications/${open.id}/request_evidence`, "POST", { document: document_, note: text }), "Request sent to the applicant."); }}>
              <div className="field">
                <label htmlFor="doc">Document to ask for</label>
                <select id="doc" value={document_} onChange={(e) => setDocument(e.target.value)}>
                  <option value="">Choose one</option>
                  {open.required_documents.map((d) => <option key={d.key} value={d.key}>{d.label}</option>)}
                </select>
              </div>
              <div className="field">
                <label htmlFor="why">What should the applicant do?</label>
                <textarea id="why" value={text} onChange={(e) => setText(e.target.value)} />
              </div>
              <div className="row">
                <button type="submit" className="secondary">Request evidence</button>
                <button type="button" onClick={() => run(() => api(`/applications/${open.id}/approve`, "POST", {}), "Approved.")}>Approve</button>
              </div>
            </form>
          )}
          <h3>History</h3>
          <ul>{open.history.map((h, i) => <li key={i}>{new Date(h.created_at).toLocaleString()}: {h.actor} {h.action}{h.detail && `. ${h.detail}`}</li>)}</ul>
        </section>
      )}
      {insights && (
        <section className="card">
          <h2>Where applicants get stuck</h2>
          <div className="scroll">
            <table>
              <thead><tr><th scope="col">Question</th><th scope="col">Times it failed a check</th></tr></thead>
              <tbody>{insights.stuck_fields.map((s) => <tr key={s.field}><td>{fieldLabel(s.field)}</td><td>{s.count}</td></tr>)}</tbody>
            </table>
          </div>
        </section>
      )}
    </>
  );
}

function App() {
  const [role, setRole] = useState(null);
  useEffect(() => { api("/session").then((s) => setRole(s.role)); }, []);
  const choose = (r) => api("/session", "POST", { role: r }).then((s) => setRole(s.role));
  return (
    <>
      <a className="skip" href="#main">Skip to content</a>
      <header>
        <h1>Citizenship application desk</h1>
        <p>An applicant files step by step. An officer reviews, asks for missing evidence and approves. All data is invented.</p>
        <nav aria-label="Demo sign-in">
          {["applicant", "officer"].map((r) => (
            <button key={r} aria-pressed={role === r} onClick={() => choose(r)}>{r === "applicant" ? "Applicant view" : "Officer view"}</button>
          ))}
        </nav>
      </header>
      <main id="main">{role === "applicant" && <Applicant />}{role === "officer" && <Officer />}</main>
    </>
  );
}

createRoot(document.getElementById("root")).render(<App />);
