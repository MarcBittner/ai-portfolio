import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

const FILES = [
  ["normal", "A normal file", "A few people joined, moved or left."],
  ["school-missing", "A school is missing", "The HR system left out one whole school."],
  ["ids-changed", "Staff ids changed", "The HR system gave many teachers new id numbers."],
];
const CORRECTED = {
  "school-missing": ["school-missing-corrected", "Corrected file: the missing school is back."],
  "ids-changed": ["ids-changed-corrected", "Corrected file: the old staff ids are back."],
};
const ROLE = { teacher: "teacher", administrator: "administrator" };
const TOUR = [
  ["pick", "Pick a file. Each one is a made-up list of staff that a school district's HR system sends."],
  ["check", "Check it. The server compares the file with the accounts it already has. Nothing is changed."],
  ["limit", "Move the limit. The file is stopped when more accounts than this would be switched off."],
  ["result", "Read the answer. A stopped file cannot be loaded; use the corrected file instead."],
];

async function api(path, method = "GET") {
  const res = await fetch(path, { method });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw Object.assign(new Error(body.message || "The server did not answer. Try again."), { status: res.status });
  return body;
}

const many = (n, one, more = one + "s") => `${n} ${n === 1 ? one : more}`;

function Tile({ n, label }) {
  return <div className="tile"><b>{n}</b><span>{label}</span></div>;
}

function People({ title, rows, note }) {
  if (!rows.length) return null;
  return (
    <details>
      <summary>{title} ({rows.length})</summary>
      <ul>{rows.map((p, i) => <li key={i}>{p.name} <span>{p.school} · {note ? note(p) : p.what}</span></li>)}</ul>
    </details>
  );
}

function App() {
  const [file, setFile] = useState("normal");
  const [limit, setLimit] = useState("10");
  const [result, setResult] = useState(null);
  const [loaded, setLoaded] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [step, setStep] = useState(-1);
  const session = useRef(null);
  const asked = useRef(0);
  const out = useRef(null);

  const limitOk = /^\d{1,3}$/.test(limit);

  async function sandbox(fresh) {
    let id = !fresh && sessionStorage.getItem("copy");
    if (!id) {
      id = (await api("/api/s", "POST")).id;
      sessionStorage.setItem("copy", id);
    }
    return id;
  }

  async function call(path, method) {
    session.current ??= sandbox();
    try {
      return await api(`/api/s/${await session.current}${path}`, method);
    } catch (e) {
      if (e.status !== 404) { session.current = null; throw e; }
      session.current = sandbox(true);
      return api(`/api/s/${await session.current}${path}`, method);
    }
  }

  async function run(work) {
    const mine = ++asked.current;
    setBusy(true);
    setError("");
    try {
      const value = await work();
      if (mine === asked.current) value?.();
    } catch (e) {
      if (mine === asked.current) setError(e.message);
    } finally {
      if (mine === asked.current) setBusy(false);
    }
  }

  const check = (f = file, l = limit, scroll = true) => run(async () => {
    const r = await call(`/preview?file=${f}&limit=${l}`);
    return () => {
      setResult(r);
      if (scroll) setTimeout(() => out.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 50);
    };
  });

  function pick(f, again) {
    asked.current++;
    setBusy(false);
    setFile(f);
    setLoaded(null);
    setError("");
    setResult(null);
    if (again) check(f);
  }

  // A new limit changes the verdict on the screen without another press.
  useEffect(() => {
    if (!result || !limitOk || Number(limit) === result.limit) return;
    const t = setTimeout(() => check(file, limit, false), 250);
    return () => clearTimeout(t);
  }, [limit]);

  const load = () => run(async () => {
    const done = await call(`/load?file=${file}&limit=${limit}`, "POST");
    const after = await call(`/preview?file=${file}&limit=${limit}`);
    return () => { setLoaded(done); setResult(after); };
  });

  const reset = () => run(async () => {
    await call("/reset", "POST");
    return () => { setFile("normal"); setLimit("10"); setResult(null); setLoaded(null); setStep(-1); window.scrollTo(0, 0); };
  });

  useEffect(() => {
    if (step < 0) return;
    const el = document.getElementById(TOUR[step][0]) || document.getElementById("check");
    el?.scrollIntoView({ behavior: "smooth", block: "center" });
    el?.classList.add("lit");
    return () => el?.classList.remove("lit");
  }, [step, result]);

  const base = file.replace("-corrected", "");
  const corrected = file.endsWith("-corrected");
  const current = result && result.file === file ? result : null;
  const nothing = current && current.accountsOff + current.teachersNew + current.teachersChanged + current.adminsNew + current.adminsChanged === 0;
  const why = !current ? "" : current.stopped ? "A stopped file cannot be loaded."
    : nothing ? "Already loaded: loading it again would change nothing."
    : Number(limit) !== current.limit ? "Checking the new limit." : "";

  return (
    <main>
      <header>
        <h1>Is this new staff file safe to load?</h1>
        <p>A school district sends a new list of its staff to the system that runs teacher evaluations (reviews of
          teachers). Whoever loads that list checks it here first, so a bad one cannot switch off people's accounts.</p>
        <p className="io"><b>In:</b> one staff file. <b>Out:</b> safe, or stopped (it cannot be loaded); who is
          new, changed or switched off; and which unfinished reviews would be left without their teacher or reviewer.</p>
      </header>

      <fieldset id="pick">
        <legend>The file that arrived (made up)</legend>
        {FILES.map(([id, name, about]) => (
          <label key={id} className={base === id ? "on" : ""}>
            <input type="radio" name="file" checked={base === id} onChange={() => pick(id)} />
            <span><b>{name}</b><small>{about}</small></span>
          </label>
        ))}
        {corrected && <p className="note">{CORRECTED[base][1]}</p>}
      </fieldset>

      <button id="check" className="go" disabled={busy || !limitOk} onClick={() => check()}>
        {busy ? "Working…" : "Check this file"}
      </button>

      <p id="limit" className="limit">
        <label htmlFor="n">Stop when more than</label>
        <input id="n" inputMode="numeric" maxLength="3" value={limit}
          onChange={(e) => setLimit(e.target.value.replace(/\D/g, ""))} />
        <span>accounts would be switched off.</span>
      </p>
      {!limitOk && <p className="err">Type a whole number from 0 to 999 to check the file.</p>}
      {error && <p className="err" role="alert">{error}</p>}

      <section id="result" ref={out} aria-live="polite">
        {current && (
          <>
            <div className={"verdict " + (current.stopped ? "stop" : !nothing && current.reasons.length ? "warn" : "safe")}>
              <h2>{current.stopped ? "Stopped" : nothing ? "Nothing to load" : current.reasons.length ? "Allowed by your limit" : "Safe to load"}</h2>
              <p>{many(current.accountsOff, "account")} would be switched off. Your limit is {current.limit}.</p>
              {current.reasons.map((r) => <p key={r}>{r}</p>)}
              {!current.stopped && current.gaps.length > 0 && !nothing &&
                <p><b>Look first:</b> {many(current.gaps.length, "unfinished review")} would lose the teacher or the reviewer (listed below).</p>}
            </div>

            <h3>Teachers</h3>
            <div className="tiles">
              <Tile n={current.teachersNew} label="new" />
              <Tile n={current.teachersChanged} label="changed" />
              <Tile n={current.teachersOff} label="would lose access" />
            </div>
            <p className="small">Administrators: {current.adminsNew} new, {current.adminsChanged} changed, {current.adminsOff} would
              lose access. The file has {current.rowsInFile} rows; {current.accountsNow} accounts are on now.</p>

            <h3>Unfinished reviews left without a teacher or reviewer: {current.gaps.length} of {current.evaluationsOpen}</h3>
            {current.gaps.length === 0 ? <p className="small">None.</p> : (
              <ul className="gaps">
                {current.gaps.slice(0, 6).map((g, i) => (
                  <li key={i}><b>{g.form}</b>, due {g.due}<span>
                    {g.teacherLost ? <>teacher <s>{g.teacher}</s></> : <>teacher {g.teacher}</>},{" "}
                    {g.evaluatorLost ? <>reviewer <s>{g.evaluator}</s></> : <>reviewer {g.evaluator}</>}</span></li>
                ))}
                {current.gaps.length > 6 && <li><details><summary>{current.gaps.length - 6} more</summary>
                  <ul>{current.gaps.slice(6).map((g, i) => <li key={i}>{g.form}, due {g.due}<span>{g.teacher}, reviewer {g.evaluator}</span></li>)}</ul>
                </details></li>}
              </ul>
            )}

            <People title="Would lose access" rows={current.off} note={(p) => ROLE[p.what]} />
            <People title="Changed" rows={current.changed} />
            <People title="New" rows={current.added} note={(p) => ROLE[p.what]} />

            <div className="actions">
              {loaded && <p className="done">Loaded in one database transaction: {loaded.teachersNew + loaded.adminsNew} added,{" "}
                {loaded.teachersChanged + loaded.adminsChanged} changed, {loaded.accountsOff} switched off.</p>}
              <button className="go" disabled={busy || !!why} onClick={load}>Load this file</button>
              {why && <p className="small">{why}</p>}
              {current.stopped && CORRECTED[base] && !corrected &&
                <button className="go alt" onClick={() => pick(CORRECTED[base][0], true)}>Use the corrected file</button>}
            </div>
          </>
        )}
      </section>

      <p className="tools">
        <button onClick={() => setStep(0)}>Show me how to use this page</button>
        <button onClick={reset} disabled={busy}>Start over</button>
        <a href={`/api/files/${file}.zip`}>Download the picked staff file</a>
      </p>

      <footer>
        <p>All schools, people and files are made up. The files follow{" "}
          <a href="https://www.imsglobal.org/oneroster-v11-final-csv-tables">OneRoster 1.1</a>, a public CSV standard for
          school lists. It says that when a file lists everyone, a person who was imported before and is now missing is to be marked for
          deletion; here that means the account is switched off.</p>
        <p>Stopping above a set number follows{" "}
          <a href="https://learn.microsoft.com/en-us/entra/identity/app-provisioning/accidental-deletions">accidental
          deletions prevention</a> in Microsoft Entra, which holds the change until an administrator allows it. The limit of
          10 is this demo's own choice.</p>
        <p>Java (Spring Boot), React and MySQL. A check changes
          nothing. A load happens completely or not at all, and the server refuses a stopped file. What you load
          changes only your own private copy of the made-up district; "Start over" undoes it.{" "}
          <a href="https://github.com/MarcBittner/ai-portfolio/tree/main/projects/staff-file-load-check">Code</a></p>
      </footer>

      {step >= 0 && (
        <div className="tour" role="dialog" aria-label="Tour">
          <p><b>{step + 1} of {TOUR.length}.</b> {TOUR[step][1]}</p>
          <button onClick={() => setStep(step + 1 < TOUR.length ? step + 1 : -1)}>{step + 1 < TOUR.length ? "Next" : "Close"}</button>
          {step + 1 < TOUR.length && <button className="quiet" onClick={() => setStep(-1)}>Close</button>}
        </div>
      )}
    </main>
  );
}

createRoot(document.getElementById("root")).render(<App />);
