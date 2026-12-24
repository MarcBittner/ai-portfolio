import { useCallback, useEffect, useRef, useState } from "react";
import { call } from "./api";
import { Batches } from "./Batches";
import { Files } from "./Files";
import { Questions } from "./Questions";
import { RuleAndRuns } from "./RuleAndRuns";
import type { Report, Sample, Work } from "./types";
import { restore, verdict } from "./view";

const KEY = "batch-load-rehearsal";

function kept(): string | null {
  try {
    return localStorage.getItem(KEY);
  } catch {
    return null; /* A browser that blocks storage still gets the sample. */
  }
}

function keep(w: Work) {
  try {
    localStorage.setItem(KEY, JSON.stringify(w));
  } catch {
    /* A full or blocked store only means a reload starts from the sample. */
  }
}

export function App() {
  const [sample, setSample] = useState<Sample | null>(null);
  const [work, setWork] = useState<Work | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const latest = useRef(0);

  const fresh = (s: Sample): Work => ({ files: s.files, rule: s.rules[0].sql, decisions: {}, receipts: [] });

  const rehearse = useCallback(async (next: Work) => {
    const mine = ++latest.current;
    setWork(next);
    setBusy("Running the load six ways");
    setError("");
    try {
      const got = await call<Report>("/api/rehearse", { files: next.files, rule: next.rule, decisions: next.decisions });
      if (mine !== latest.current) return;
      setReport(got);
      keep(next);
    } catch (e) {
      if (mine === latest.current) setError((e as Error).message);
    } finally {
      if (mine === latest.current) setBusy("");
    }
  }, []);

  const begin = useCallback(async () => {
    setError("");
    try {
      const s = await call<Sample>("/api/sample");
      setSample(s);
      await rehearse(restore(kept()) ?? fresh(s));
    } catch (e) {
      setError((e as Error).message);
    }
  }, [rehearse]);

  useEffect(() => void begin(), [begin]);

  async function load() {
    if (!work || busy) return;
    const mine = ++latest.current;
    setBusy("Loading");
    setError("");
    try {
      const got = await call<Report>("/api/load", { files: work.files, rule: work.rule, decisions: work.decisions, loaded: work.receipts.length > 0 });
      if (mine !== latest.current || !got.receipt) return;
      const next = { ...work, receipts: [...work.receipts, got.receipt] };
      setWork(next);
      keep(next);
    } catch (e) {
      if (mine === latest.current) setError((e as Error).message);
    } finally {
      if (mine === latest.current) setBusy("");
    }
  }

  function undo() {
    if (!work) return;
    const next = { ...work, receipts: [] };
    setWork(next);
    keep(next);
  }

  const go = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });

  if (!sample || !work) return (
    <main><h1>Can tonight's load go to production?</h1>
      {error ? <p className="error" role="alert">{error} <button onClick={begin}>Try again</button></p> : <p>Getting tonight's files…</p>}
    </main>);

  const v = report && verdict(report, work);
  const loaded = work.receipts.length > 0;
  return (
    <>
      <header>
        <strong>Batch load rehearsal</strong>
        <button onClick={() => rehearse(fresh(sample))}>Reset sample data</button>
      </header>
      <main>
        <h1>Can tonight's load go to production?</h1>
        <p className="lead">
          Five systems at an eye-drop maker feed one table that answers a client's question: what happened to this batch?
          For the data engineer who owns that load: this page runs your load rule on tonight's files in a copy, six ways, such as
          a retry, a crash and a backfill. It then compares what is stored with what the sources sent. All data is invented.
        </p>
        {error && <p className="error" role="alert">{error} <button onClick={() => rehearse(work)}>Try again</button></p>}
        {busy && <p className="busy" role="status">{busy}…</p>}
        {v && (
          <section className={`verdict ${v.tone}`} aria-live="polite" aria-busy={!!busy}>
            <div>
              <h2>{v.title}</h2>
              <ul>{v.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
              <div className="row">
                {v.next === "rule" && <button className="primary" onClick={() => go("rule")}>1. Fix the load rule</button>}
                {v.next === "questions" && <button className="primary" onClick={() => go("questions")}>2. Answer the questions</button>}
                {v.next === "load" && <button className="primary" disabled={!!busy} onClick={load}>Load into production</button>}
                {v.next === "again" && <button className="primary" disabled={!!busy || work.receipts.length > 4} onClick={load}>Run the same load again</button>}
                {v.next === "again" && <button disabled={!!busy} onClick={undo}>Undo the load</button>}
                {v.next === "again" && work.receipts.length > 4 && <span>Five runs are enough. Undo the load to start over.</span>}
              </div>
            </div>
            {v.example.length > 0 && (
              <p className="example">
                <span>{v.example[0]}</span><b className="bad">{v.example[1]}</b><span>{v.example[2]}</span><b>{v.example[3]}</b>
              </p>)}
          </section>)}
        {report && (
          <>
            <RuleAndRuns rules={sample.rules} report={report} rule={work.rule} locked={loaded} busy={!!busy}
              onRule={(rule) => rehearse({ ...work, rule })} />
            <Questions findings={report.findings} locked={loaded} canLoad={report.can_load}
              onAnswer={(id, value) => {
                const decisions = { ...work.decisions };
                if (value) decisions[id] = value; else delete decisions[id];
                void rehearse({ ...work, decisions });
              }} />
            <Batches report={report} loaded={loaded} work={work} sql={sample.answers_sql} />
            <Files sample={sample} files={work.files} report={report} locked={loaded}
              onFiles={(files) => rehearse({ ...work, files })} />
          </>)}
      </main>
    </>
  );
}
