import { StrictMode, useCallback, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { ApiError, call } from "./api";
import type { Pause, PauseResult, PlanId, Repair, Result, Sample, SignOffRecord } from "./api";
import { Matrix } from "./Matrix";
import { TraceView } from "./TraceView";
import "./style.css";

const START_PAUSE: Pause = { arrivals: 900, capacity: 1500, minutes: 12, limit: 45 };
const PAUSE_FIELDS: [keyof Pause, string][] = [
  ["arrivals", "Deposits arriving a minute"], ["capacity", "Deposits the service can post a minute"],
  ["minutes", "Minutes the queue is stopped"], ["limit", "Back to normal within, minutes"],
];
const TABS = ["Round 1: as submitted", "Round 2: after review", "Column rename"];
const SIGN: Record<PlanId, string> = { rolling: "Sign off rolling deploy", drain: "Sign off drain and switch" };
type Refusal = { message: string; reasons: string[] };

function App() {
  const [samples, setSamples] = useState<Sample[]>([]);
  const [hasModel, setHasModel] = useState(false);
  const [tab, setTab] = useState("");
  const [text, setText] = useState("");
  const [drilled, setDrilled] = useState("");
  const [result, setResult] = useState<Result | null>(null);
  const [planId, setPlanId] = useState<PlanId>("rolling");
  const [cell, setCell] = useState("");
  const [req, setReq] = useState("");
  const [pause, setPause] = useState(START_PAUSE);
  const [pauseResult, setPauseResult] = useState<PauseResult | null>(null);
  const [repair, setRepair] = useState<Repair | null>(null);
  const [record, setRecord] = useState<SignOffRecord | null>(null);
  const [refusal, setRefusal] = useState<Refusal | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const turn = useRef(0);
  const traceBox = useRef<HTMLElement>(null);

  const clear = () => { setRepair(null); setRecord(null); setRefusal(null); setError(""); setCell(""); setReq(""); };

  const run = useCallback(async (file: string) => {
    const mine = ++turn.current;
    clear();
    setBusy("drill");
    try {
      const r = await call<Result>("/api/drill", { text: file });
      if (mine !== turn.current) return;
      setResult(r);
      setDrilled(file);
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
    } finally {
      if (mine === turn.current) setBusy("");
    }
  }, []);

  // On a phone the replay is below the list that chooses it.
  const showTrace = () => {
    if (matchMedia("(max-width: 980px)").matches) setTimeout(() => traceBox.current?.scrollIntoView({ behavior: "smooth" }));
  };

  const open = useCallback((s: Sample) => { setTab(s.id); setText(s.text); setPlanId("rolling"); void run(s.text); }, [run]);

  function choose(s: Sample) {
    if (location.hash !== `#${s.id}`) history.pushState(null, "", `#${s.id}`);
    open(s);
  }

  const load = useCallback(async (fresh: boolean) => {
    try {
      const r = await call<{ samples: Sample[]; model: boolean }>("/api/samples");
      setSamples(r.samples);
      setHasModel(r.model);
      setPause(START_PAUSE);
      if (fresh) history.replaceState(null, "", location.pathname);
      open(r.samples.find((s) => `#${s.id}` === location.hash) ?? r.samples[0]);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [open]);

  useEffect(() => { void load(false); }, [load]);
  useEffect(() => {
    const back = () => { if (samples.length) open(samples.find((s) => `#${s.id}` === location.hash) ?? samples[0]); };
    addEventListener("popstate", back);
    return () => removeEventListener("popstate", back);
  }, [samples, open]);
  useEffect(() => {
    let live = true;
    const t = setTimeout(() => {
      call<PauseResult>("/api/pause", pause).then((r) => live && setPauseResult(r)).catch(() => live && setPauseResult(null));
    }, 200);
    return () => { live = false; clearTimeout(t); };
  }, [pause]);

  async function askRepair() {
    const mine = ++turn.current;
    setBusy("repair"); setRepair(null); setError("");
    try {
      const r = await call<Repair>("/api/repair", { text: drilled });
      if (mine === turn.current) setRepair(r);
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
    } finally {
      if (mine === turn.current) setBusy("");
    }
  }

  function useRepair() {
    if (!repair?.result) return;
    setText(repair.text); setDrilled(repair.text); setResult(repair.result);
    clear();
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  async function signOff() {
    const mine = ++turn.current;
    setBusy("sign"); setRecord(null); setRefusal(null);
    try {
      const r = await call<SignOffRecord>("/api/signoff", { text: drilled, plan: planId, pause: planId === "drain" ? pause : undefined });
      if (mine === turn.current) setRecord(r);
    } catch (e) {
      const a = e as ApiError;
      if (mine === turn.current) setRefusal({ message: a.message, reasons: a.reasons });
    } finally {
      if (mine === turn.current) setBusy("");
    }
  }

  function download() {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([JSON.stringify(record, null, 2)], { type: "application/json" }));
    a.download = "sign-off.json";
    a.click();
    URL.revokeObjectURL(a.href);
  }

  const stale = text !== drilled;
  const plan = result?.plans[planId];
  const passes = (p: PlanId) => !!result && !result.plans[p].forward.failed && !result.plans[p].back.failed
    && (p === "rolling" || !!pauseResult?.ok);
  const clean = !!result && Object.values(result.plans).every((p) => !p.forward.failed && !p.back.failed);
  const ok = passes(planId);
  const other: PlanId = planId === "rolling" ? "drain" : "rolling";
  const inCell = plan && cell ? plan.examples[cell] ?? {} : null;
  const shownReq = plan ? (inCell ? (inCell[req] ? req : Object.keys(inCell)[0]) : (plan.best[req] ? req : Object.keys(plan.best)[0])) : "";
  const traceId = plan && shownReq ? (inCell ? inCell[shownReq] : plan.best[shownReq]) : "";
  const failing = traceId ? result?.traces[traceId] : undefined;
  const trace = failing ?? (plan?.proof ? result?.traces[plan.proof] : undefined);
  const shownCell = traceId ? traceId.split("-")[0].replace(/^(.).*(.)$/, "$1$2") : "";

  return (
    <>
      <header className="top">
        <strong>Posting release sign-off</strong>
        <nav aria-label="Release">
          {samples.map((s, i) => (
            <button key={s.id} aria-pressed={tab === s.id} disabled={busy === "sign"} onClick={() => choose(s)}>{TABS[i] ?? s.title}</button>
          ))}
        </nav>
        <button className="quiet" onClick={() => void load(true)}>Reset sample data</button>
      </header>

      <main>
        <p className="intro"><b>For the architect who signs off a release of the service that posts deposits.</b> This page runs the release's own SQL through crashes, resends and a rollback, then says ready or hold. If it says hold, read why, then press <b>Find a repair</b>.</p>
        {error && <p className="error" role="alert">{error}</p>}
        {!result && !error && <p className="wait">Running the first release through its rollout…</p>}
        {result && plan && (
          <div className={busy === "drill" || stale ? "dim" : ""}>
            <section className={`verdict ${ok ? "go" : "hold"}`} aria-live="polite">
              <div className="stamp">{ok ? "Ready" : "Hold"}</div>
              <div>
                <h1>{ok
                  ? `${result.title}: ${plan.label.toLowerCase()} may be signed off`
                  : `${result.title}: do not ship with a ${plan.label.toLowerCase()}`}</h1>
                {failing && !ok
                  ? <p>Its SQL ran through {plan.forward.total + plan.back.total} cases of crash, resend and rollback on a real SQLite database. {plan.forward.failed + plan.back.failed} of them break a rule. The simplest: {Object.values(result.traces[Object.values(plan.best)[0]].seen)[0]}.</p>
                  : <p>{ok
                    ? `${plan.forward.total + plan.back.total} cases of crash, resend and rollback were run on a real SQLite database. All of them end with the right books.`
                    : pauseResult?.words ?? "The pause below needs four valid numbers."}</p>}
                {!ok && passes(other) && (
                  <p className="hint">{result.plans[other].label} passes. <button className="link" onClick={() => { setPlanId(other); setCell(""); setReq(""); setRefusal(null); setRecord(null); }}>Look at that plan</button></p>
                )}
              </div>
            </section>

            <section className="plans" aria-label="How to roll it out">
              {(["rolling", "drain"] as const).map((p) => {
                const x = result.plans[p];
                return (
                  <label key={p} className={planId === p ? "plan on" : "plan"}>
                    <input type="radio" name="plan" checked={planId === p}
                      onChange={() => { setPlanId(p); setCell(""); setReq(""); setRecord(null); setRefusal(null); }} />
                    <span>
                      <b>{x.label}</b>
                      <small>{p === "rolling" ? "Old and new run side by side. No pause for members."
                        : "Stop the queue, let it empty, then switch. Members wait."}</small>
                      <span className="ways">
                        <i className={x.forward.failed ? "bad" : "good"}>Rollout: {x.forward.failed} of {x.forward.total} cases fail</i>
                        <i className={x.back.failed ? "bad" : "good"}>Rollback: {x.back.failed} of {x.back.total} cases fail</i>
                      </span>
                    </span>
                  </label>
                );
              })}
              <div className="act">
                <button className={ok ? "primary" : ""} disabled={!!busy || stale || (planId === "drain" && !pauseResult)} onClick={() => void signOff()}>
                  {busy === "sign" ? "Running it again…" : SIGN[planId]}
                </button>
                <button className={ok ? "" : "primary"} disabled={!!busy || stale || clean} onClick={() => void askRepair()}>
                  {busy === "repair" ? "Trying repairs…" : "Find a repair"}
                </button>
                {stale && <small>The file has changed. Run the drill first.</small>}
              </div>
            </section>

            {planId === "drain" && (
              <section className="pause">
                <h2>What the pause costs</h2>
                <div className="fields">
                  {PAUSE_FIELDS.map(([k, label]) => (
                    <label key={k}>{label}
                      <input type="number" min={k === "capacity" ? 1 : 0} value={Number.isNaN(pause[k]) ? "" : pause[k]}
                        onChange={(e) => { setPause({ ...pause, [k]: e.target.valueAsNumber }); setRecord(null); setRefusal(null); }} />
                    </label>
                  ))}
                </div>
                <p className={pauseResult?.ok ? "good" : "bad"}>{pauseResult?.words ?? "Fill in all four numbers: up to 1,000,000 deposits and 1,440 minutes. The service must post more than 0."}</p>
              </section>
            )}

            {refusal && (
              <section className="refusal" role="alert">
                <h2>{refusal.message}</h2>
                <ul>{refusal.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
              </section>
            )}
            {record && (
              <section className="record" role="status">
                <h2>Signed off: {record.release}, {record.plan.toLowerCase()}</h2>
                <p>The server ran all {record.cases_run} cases again before it signed. The record belongs to this exact file: <code>{record.sha256}</code></p>
                <button onClick={download}>Download sign-off record</button>
              </section>
            )}

            {repair && (
              <section className="repair">
                <h2>{repair.source === "none" ? "No repair found" : "A repair that passes every case"}</h2>
                <p className="source">{repair.source !== "none" && <>Written by: <b>{repair.source === "model" ? `language model (${repair.label})` : repair.label}</b>. </>}{repair.note}</p>
                {repair.source === "none"
                  ? <p>None of the built-in edits makes this release safe. The advice next to each failure says what to change by hand.</p>
                  : <>
                    {repair.summary && <p>The model says: “{repair.summary}” The drill, not this sentence, decided that it passes.</p>}
                    {repair.edits.length > 0 && <ol>{repair.edits.map((e) => <li key={e.title}><b>{e.title}.</b> {e.why}</li>)}</ol>}
                    <pre className="diff">{repair.diff.map((d, i) => <span key={i} className={d.kind}>{d.kind === "gap" ? "⋯" : `${{ add: "+", del: "-", same: " " }[d.kind]} ${d.text}`}{"\n"}</span>)}</pre>
                    <button className="primary" onClick={useRepair}>Use this repair</button>
                  </>}
              </section>
            )}

            <div className="cols">
              <section>
                <h2>{failing ? "Where it breaks" : "Where it could break"}</h2>
                <p className="sub">A queue can deliver a deposit twice. Each box is one pair of instances that may both see it.</p>
                <Matrix plan={plan} today={result.today} picked={cell || shownCell} pick={(c) => { setCell(c); setReq(""); showTrace(); }} />
                <h2>What must be true</h2>
                <ul className="reqs">
                  {plan.requirements.map((r) => (
                    <li key={r.key} className={r.failed ? "bad" : "good"}>
                      {r.failed
                        ? <button aria-pressed={shownReq === r.key} onClick={() => { setCell(""); setReq(r.key); showTrace(); }}>{r.label}<small>{r.failed} of {r.total} fail</small></button>
                        : <span>{r.label}<small>passes</small></span>}
                    </li>
                  ))}
                </ul>
              </section>
              <section ref={traceBox}>
                <h2>{failing ? "The shortest way to break it" : "One case that passes, step by step"}</h2>
                {trace ? (
                  <>
                    {failing && inCell && Object.keys(inCell).length > 1 && (
                      <div className="chips">{Object.keys(inCell).map((k) => (
                        <button key={k} aria-pressed={k === shownReq} onClick={() => setReq(k)}>{plan.requirements.find((r) => r.key === k)?.label}</button>
                      ))}</div>
                    )}
                    <p className="story">{trace.story}</p>
                    {failing && <p className="advice"><b>What to change:</b> {result.advice[shownReq] ?? "This is your own requirement. The query returned a row for this case."}</p>}
                    <TraceView trace={trace} />
                  </>
                ) : <p>Every case this plan allows ends with the right books.</p>}
              </section>
            </div>
          </div>
        )}

        {samples.length > 0 && (
          <section className="file">
            <h2>The release file</h2>
            <p className="sub">This is the SQL that was run. Change it, or paste your own release in the same shape. {hasModel ? "“Find a repair” sends this file to a language model first and checks its answer." : "No model is connected, so “Find a repair” uses built-in rules."}</p>
            <textarea aria-label="Release file" spellCheck={false} value={text} onChange={(e) => { setText(e.target.value); setRecord(null); setRefusal(null); }} />
            <div className="act row">
              <button className="primary" disabled={!!busy} onClick={() => void run(text)}>{busy === "drill" ? "Running…" : "Run the drill"}</button>
              {error && <span className="error">{error}</span>}
            </div>
            <details>
              <summary>How the file works</summary>
              <ul>
                <li><code>ACK;</code> tells the queue the deposit is done. Without it the queue delivers the deposit again.</li>
                <li><code>PUBLISH;</code> announces the deposit at once. Rows in a table called <code>outbox</code> are announced later by the platform.</li>
                <li><code>SKIP IF UNCHANGED;</code> ends as a duplicate when the statement before it changed no row. <code>SKIP IF FOUND;</code> does so when the SELECT before it returned a row.</li>
                <li>Values: <code>:tenant_id</code>, <code>:account_no</code>, <code>:event_id</code>, <code>:amount_cents</code>.</li>
                <li>Add your own requirement with <code>-- @check Words</code> and one SELECT that returns a row for each violation. It can also read <code>drill_event</code> and <code>drill_published</code>.</li>
              </ul>
            </details>
          </section>
        )}
      </main>
      <footer>All institutions, accounts and releases are invented. Nothing you paste is kept.</footer>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
