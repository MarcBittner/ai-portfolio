import { useCallback, useEffect, useRef, useState } from "react";
import { call } from "./api";
import { Changes } from "./Changes";
import { Files } from "./Files";
import { Issues } from "./Issues";
import type { Best, Report, Work, Workspace } from "./types";
import { headline, many, money, releaseNote } from "./view";

const KEY = "crm-release";
const sampleWork = async (): Promise<Work> => {
  const workspace = await call<Workspace>("/api/sample");
  return { workspace, included: workspace.changes.map((c) => c.id), fixes: [], best: null };
};
function kept(): Work | null {
  try {
    const w = JSON.parse(sessionStorage.getItem(KEY) ?? "null") as Work | null;
    return w?.workspace?.org && w.workspace.changes && w.included && w.fixes ? w : null;
  } catch {
    return null;
  }
}

export function App() {
  const [work, setWork] = useState<Work | null>(kept);
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [again, setAgain] = useState(0);
  const latest = useRef(work);
  latest.current = work;

  const reset = useCallback(async () => {
    try {
      const fresh = await sampleWork();
      setReport(null); // it may name changes that the sample does not have
      setWork(fresh);
      setError("");
      setNote("");
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);
  useEffect(() => {
    if (!work) void reset();
  }, [work, reset]);

  useEffect(() => {
    if (!work) return;
    try {
      sessionStorage.setItem(KEY, JSON.stringify(work));
    } catch {
      // A full or blocked store only costs the reload.
    }
    const stop = new AbortController();
    setBusy(true);
    const wait = setTimeout(async () => {
      try {
        setReport(await call<Report>("/api/check", work, stop.signal));
        setError("");
        setBusy(false);
      } catch (e) {
        if ((e as Error).name === "AbortError") return;
        setError((e as Error).message);
        setBusy(false);
      }
    }, 150);
    return () => {
      clearTimeout(wait);
      stop.abort();
    };
  }, [work, again]);

  const findBest = async () => {
    if (!work) return;
    setBusy(true);
    try {
      const best = await call<Best>("/api/best", work);
      if (latest.current !== work) return; // edited while it was searching
      if (!best.included.length) {
        const why = !best.complete ? "There were too many combinations to try in time."
          : report?.not_checked.length ? "No release can be cleared before the files under Not checked are read." : "No set of changes is safe within these hours.";
        setNote(`${why} Your ticks are as they were.`);
        setBusy(false);
        return;
      }
      setWork({ ...work, included: best.included, fixes: best.fixes, best });
      setNote("");
    } catch (e) {
      if (latest.current !== work) return;
      setError((e as Error).message);
      setBusy(false);
    }
  };

  if (!work || !report)
    return <main><h1>CRM release desk</h1>{error ? <p className="alert" role="alert">{error} <button onClick={() => (work ? setAgain((n) => n + 1) : void reset())}>Try again</button></p> : <p>Loading the sample org…</p>}{error && work && <button onClick={() => void reset()}>Reset sample data</button>}</main>;

  const { workspace: ws } = work;
  const edit = (change: Partial<Workspace>) => setWork({ ...work, workspace: { ...ws, ...change }, best: null });
  const all = ws.changes.map((c) => c.id);
  const left = work.best && work.best.included.join() === report.included.join() ? work.best.left_out : [];
  return (
    <>
      <header><span className="brand">CRM release desk</span><button className="quiet" onClick={() => void reset()}>Reset sample data</button></header>
      <main aria-busy={busy}>
        <h1 data-verdict={report.issues.length ? "stop" : report.verdict === "go" && !report.over.length ? "go" : "unsure"}>{headline(report, ws.changes.length)}</h1>
        <p className="intro">
          For the manager of a Salesforce and Power Platform team. Each admin tested alone. This desk puts their changes together, runs next week's {report.records} renewals
          through the flows, and shows what would stop working in Salesforce, Power Automate and Power BI. Press the blue button to get the changes that can go on Thursday.
          The brokerage and its data are invented.
        </p>
        {error && <p className="alert" role="alert">{error} <button onClick={() => setAgain((n) => n + 1)}>Try again</button></p>}
        <div className="row main-actions">
          <button className="primary" disabled={busy} onClick={() => void findBest()}>Find the best release that fits</button>
          <button onClick={() => setWork({ ...work, included: all, fixes: [], best: null })}>Tick all changes again</button>
          <a className="jump" href="#result">{report.issues.length ? `See ${report.issues.length === 1 ? "the problem" : `the ${report.issues.length} problems`}` : "See the result"}</a>
          <span role="status">{note}</span>
        </div>
        <div className="desk">
          <Changes {...{ work, report, left, edit }} toggle={(id) => setWork({ ...work, included: work.included.includes(id) ? work.included.filter((x) => x !== id) : [...work.included, id] })} />
          <section className="result" id="result">
            {report.issues.length > 0 && <Issues report={report} apply={(id) => setWork({ ...work, fixes: [...work.fixes.filter((x) => x !== id), id] })} include={(id) => setWork({ ...work, included: [...work.included, id] })} />}
            {report.not_checked.length > 0 && (
              <div className="card unsure"><h2>Not checked</h2><p>This desk could not read or run all of this, so it will not call the release safe.</p>
                <ul>{report.not_checked.map((n) => <li key={n.file}><code>{n.file}</code><br />{n.why}</li>)}</ul></div>
            )}
            {report.fixes.length > 0 && (
              <div className="card"><h2>Fixes in this release</h2>
                <ul className="fixes">{report.fixes.map((f) => (
                  <li key={f.id}><div className="row between"><span><b>{f.title}</b><br /><small>{f.file}, {many(f.hours, "hour")} for {f.owner}</small></span>
                    <button className="link" onClick={() => setWork({ ...work, fixes: work.fixes.filter((x) => x !== f.id) })}>Take back</button></div><Diff lines={f.diff} /></li>
                ))}</ul></div>
            )}
            {report.included.length > 0 && <div className="card"><h2>What users will notice next week</h2>
              {report.confirm.length ? <><p>Differences that are not faults. Check that they are what was asked for.</p>
                <ul className="confirm">{report.confirm.map((c) => <li key={c.text}><span>{c.text}</span><b>{many(c.records, "record")}</b></li>)}</ul></> : <p>Nothing else changes for the renewals in the sample week.</p>}
              <p className="quietline">Automatic emails in the week: {report.today.emails} today, {report.after.emails} after the release. Tasks: {report.today.tasks} today, {report.after.tasks} after.</p></div>}
            <Note text={releaseNote(ws, report, work.best)} />
          </section>
        </div>
        <Files ws={ws} edit={edit} notChecked={report.not_checked} />
        <p className="quietline">{report.money && `The ${report.money} shown with a problem is the sum over its renewals in renewals.csv. `}{report.issues.some((i) => i.premium > 0) && `The largest single problem touches ${money(Math.max(...report.issues.map((i) => i.premium)))}.`}</p>
      </main>
    </>
  );
}

export function Diff({ lines }: { lines: string[] }) {
  return <details><summary>Show the change in the file</summary><pre className="diff">{lines.map((l, i) => <span key={i} className={l[0] === "+" ? "add" : l[0] === "-" ? "del" : l[0] === "@" ? "at" : ""}>{l || " "}{"\n"}</span>)}</pre></details>;
}

function Note({ text }: { text: string }) {
  const [said, setSaid] = useState("");
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setSaid("Copied.");
    } catch {
      setSaid("This browser blocks copying. Select the text instead.");
    }
  };
  return (
    <div className="card"><h2>Release note for the team</h2>
      <textarea readOnly rows={10} value={text} aria-label="Release note" />
      <div className="row"><button onClick={() => void copy()}>Copy the note</button><span role="status">{said}</span></div></div>
  );
}
