import { useEffect, useState } from "react";
import { call } from "./api";
import { PROBLEM, visible, type Fix, type Report, type Single } from "./view";

const TOUR = [
  { at: "verdict", title: "The question", text: "A clinic is about to switch on a result inbox. This sample day of its lab messages shows whether every result reaches the right person." },
  { at: "setup", title: "Change the setup", text: "Each box is one change an engineer makes for this clinic. Tick one and the whole day is replayed." },
  { at: "results", title: "See what goes wrong", text: "Every problem says why. Open a row to read the message the lab sent." },
  { at: "own", title: "Try your own message", text: "Change a value or a code and see where that one result would land." },
  { at: "note", title: "Hand it over", text: "The note lists the setup, what is still wrong and who owns the open items." },
];

export function App() {
  const [fixes, setFixes] = useState<Fix[]>([]);
  const [on, setOn] = useState<string[]>([]);
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState("");
  const [all, setAll] = useState(false);
  const [text, setText] = useState("");
  const [single, setSingle] = useState<Single | null>(null);
  const [singleError, setSingleError] = useState("");
  const [copied, setCopied] = useState("");
  const [step, setStep] = useState<number | null>(null);

  useEffect(() => {
    call<{ fixes: Fix[]; example: string }>("/api/site").then((s) => { setFixes(s.fixes); setText(s.example); }).catch((e) => setError(e.message));
  }, []);
  useEffect(() => {
    let current = true;
    setSingle(null);
    setCopied("");
    call<Report>("/api/replay", { fixes: on }).then((r) => { if (current) { setReport(r); setError(""); } }).catch((e) => current && setError(e.message));
    return () => { current = false; };
  }, [on]);
  useEffect(() => {
    if (step !== null) document.getElementById(TOUR[step].at)?.scrollIntoView({ block: "start", behavior: "smooth" });
  }, [step]);

  const toggle = (id: string) => setOn((v) => (v.includes(id) ? v.filter((x) => x !== id) : [...v, id]));
  const tryIt = () => call<Single>("/api/message", { hl7: text, fixes: on }).then((r) => { setSingle(r); setSingleError(""); }).catch((e) => { setSingle(null); setSingleError(e.message); });
  const copy = () => navigator.clipboard.writeText(report!.note).then(() => setCopied("Copied"), () => setCopied("Copy failed: select the text"));
  const mark = (id: string) => (step !== null && TOUR[step].at === id ? "card lit" : "card");

  return (
    <main className={step !== null ? "touring" : ""}>
      <header>
        <h1>Will a lab result get lost when this clinic goes live?</h1>
        <p>Replay a day of lab results from a clinic's record system into a clinician inbox, fix the setup, and get a go-live note. The clinic, patients and results are invented.</p>
        <button onClick={() => setStep(0)}>Start the guided tour</button>
      </header>
      {error && <p className="error" role="alert">{error}</p>}
      {!report ? !error && <p>Replaying the sample day…</p> : (
        <>
          <section id="verdict" className={`${mark("verdict")} verdict ${report.ready ? "go" : "stop"}`} aria-live="polite">
            <h2>{report.ready ? "Go: every result lands where it should" : "Not yet"}</h2>
            <p>{report.site}: {report.correct} of {report.total} messages end where they should.</p>
            <ul className="tiles">
              {Object.entries(PROBLEM).filter(([k]) => k !== "wrong" || report.counts.wrong).map(([k, label]) => (
                <li key={k} className={report.counts[k] ? "bad" : ""}><b>{report.counts[k]}</b><span>{label}</span></li>
              ))}
            </ul>
          </section>

          <section id="setup" className={mark("setup")}>
            <h2>Setup for this clinic</h2>
            <div className="row">
              <button onClick={() => setOn(fixes.map((f) => f.id))}>Apply all changes</button>
              <button className="plain" onClick={() => setOn([])}>Start again</button>
            </div>
            {fixes.map((f) => (
              <label key={f.id} className="fix">
                <input type="checkbox" checked={on.includes(f.id)} onChange={() => toggle(f.id)} />
                <span>{f.label}<small>{f.why}</small></span>
              </label>
            ))}
          </section>

          <section id="results" className={mark("results")}>
            <h2>{all ? "All messages" : "Problems"}</h2>
            <button className="plain" onClick={() => setAll(!all)}>{all ? "Show problems only" : "Show all messages"}</button>
            {!visible(report.rows, all).length && <p>No problems left.</p>}
            <ul className="results">
              {visible(report.rows, all).map((r, i) => (
                <li key={`${r.control_id}-${i}`} className={r.problem ? "bad" : ""}>
                  <div><b>{r.test}</b> {r.shown}</div>
                  <div>{r.patient} · {r.clinician}</div>
                  <div><span className={`queue ${r.queue}`}>{r.queue}</span> {r.reason}{r.owner && ` · owner: ${r.owner}`}</div>
                  {r.problem && <div className="why">{PROBLEM[r.problem]}</div>}
                  <details><summary>Message {r.control_id}</summary><pre>{r.message}</pre></details>
                </li>
              ))}
            </ul>
            <details><summary>The SQL that looks up each result</summary><pre>{report.sql}</pre></details>
          </section>

          <section id="own" className={mark("own")}>
            <h2>Try your own message</h2>
            <p>Uses the setup ticked above. Nothing you type is stored. Use made-up data only.</p>
            <textarea aria-label="HL7 result message" rows={8} value={text} maxLength={4000} spellCheck={false} onChange={(e) => setText(e.target.value)} />
            <button onClick={tryIt}>Where does it land?</button>
            {singleError && <p className="error" role="alert">{singleError}</p>}
            {single && <p className="answer" role="status">{single.test} {single.shown} goes to <span className={`queue ${single.queue}`}>{single.queue}</span>: {single.reason}.</p>}
          </section>

          <section id="note" className={mark("note")}>
            <h2>Go-live note</h2>
            <button onClick={copy}>Copy the note</button> <span role="status">{copied}</span>
            <pre className="note">{report.note}</pre>
          </section>
        </>
      )}
      {step !== null && (
        <aside className="tour" role="dialog" aria-label="Guided tour">
          <b>{step + 1} of {TOUR.length}: {TOUR[step].title}</b>
          <p>{TOUR[step].text}</p>
          <div className="row">
            <button className="plain" disabled={step === 0} onClick={() => setStep(step - 1)}>Back</button>
            <button onClick={() => setStep(step === TOUR.length - 1 ? null : step + 1)}>{step === TOUR.length - 1 ? "Finish" : "Next"}</button>
            <button className="plain" onClick={() => setStep(null)}>Close tour</button>
          </div>
        </aside>
      )}
    </main>
  );
}
