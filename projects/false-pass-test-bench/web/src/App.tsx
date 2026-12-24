import { type FormEvent, useCallback, useEffect, useRef, useState } from "react";
import * as api from "./api";
import { Detail } from "./Detail";
import { load, save, saveFile } from "./keep";
import type { Build, Ran, Row, Workspace } from "./types";
import { headline, LABELS, idInAddress, nextStep, outOfDate, putTest, requirementProblem, rowsOf } from "./view";

export function App() {
  const [ws, setWs] = useState<Workspace | null>(null);
  const [ran, setRan] = useState<Ran | null>(null);
  const [builds, setBuilds] = useState<Build[]>([]);
  const [open, setOpenId] = useState<string | null>(() => idInAddress(window.location.hash));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const latest = useRef(0);

  const attempt = useCallback(async (work: () => Promise<void>) => {
    setBusy(true);
    setError("");
    setNote("");
    try {
      await work();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }, []);

  // The open requirement is in the address, so Back, Forward and reload keep the reader's place.
  const setOpen = useCallback((id: string | null) => {
    if (id !== idInAddress(window.location.hash)) window.history.pushState(null, "", id ? `#${id}` : window.location.pathname);
    setOpenId(id);
  }, []);
  useEffect(() => {
    const follow = () => { setOpenId(idInAddress(window.location.hash)); setError(""); setNote(""); };
    window.addEventListener("popstate", follow);
    return () => window.removeEventListener("popstate", follow);
  }, []);

  const run = useCallback((w: Workspace) => attempt(async () => {
    const mine = ++latest.current;
    const result = await api.runAll(w);
    if (mine === latest.current) setRan({ ws: w, result });
  }), [attempt]);

  const reset = useCallback(() => attempt(async () => {
    const s = await api.getSample();
    setBuilds(s.builds);
    setOpen(null);
    setWs(s.workspace);
    await run(s.workspace);
  }), [attempt, run, setOpen]);

  useEffect(() => {
    const kept = load();
    if (!kept) {
      reset();
      return;
    }
    setWs(kept.ws);
    setRan(kept.ran);
    attempt(async () => setBuilds((await api.getSample()).builds));
  }, [attempt, reset]);

  useEffect(() => { if (ws) save({ ws, ran }); }, [ws, ran]);
  useEffect(() => { window.scrollTo(0, 0); }, [open]);

  if (!ws) {
    return <main><h1>False pass test bench</h1>
      <p role="status">{error || "Starting the bench…"}</p>{error && <button onClick={reset}>Try again</button>}</main>;
  }

  const strengthenAll = () => attempt(async () => {
    let w = ws;
    const skipped: string[] = [];
    const changed: string[] = [];
    for (const r of ws.requirements) {
      try {
        const c = await api.strengthen(w, r.id);
        if (c.added.length + c.removed.length === 0) continue;
        w = putTest(w, c.test);
        changed.push(c.removed.length ? `${c.test.id} (wrong check removed)` : c.test.id);
      } catch (e) {
        skipped.push(`${r.id}: ${(e as Error).message}`);
      }
    }
    setWs(w);
    await run(w);
    setNote(changed.length ? `Checks added to ${changed.join(", ")}, and all tests run again.` : "No check is missing.");
    window.scrollTo(0, 0);
    if (skipped.length) setError(`Not changed. ${skipped.join(" ")}`);
  });

  const openFile = (file: File | undefined) => file && attempt(async () => {
    if (file.size > 380_000) throw new Error("This file is too large for a workspace.");
    let w: Workspace;
    try {
      w = JSON.parse(await file.text());
    } catch {
      throw new Error("This file is not a workspace saved from this page.");
    }
    const result = await api.runAll(w);
    setWs(w);
    setRan({ ws: w, result });
    setOpen(null);
  });

  const head = headline(ws, ran);
  const next = ran && !ws.requirements.some((r) => outOfDate(ws, ran, r.id)) ? nextStep(rowsOf(ws, ran)) : null;
  const row = (id: string): Row | undefined => ran?.result.requirements.find((r) => r.id === id);

  return <main>
    <header>
      <div>
        <h1>False pass test bench</h1>
        <p className="quiet">For system test engineers. A passing test is proof only if it fails when the software breaks the requirement. This bench runs each test on software broken on purpose.</p>
      </div>
      <div className="tools">
        <label>Build under test{" "}
          <select value={ws.build} disabled={busy} onChange={(e) => { setNote(""); setWs({ ...ws, build: e.target.value }); }}>
            {(builds.length ? builds.map((b) => b.id) : [ws.build]).map((b) => <option key={b}>{b}</option>)}
          </select>
        </label>
        <button className="main" disabled={busy} onClick={() => run(ws)}>{busy ? "Running…" : "Run all tests"}</button>
        <button disabled={busy} onClick={reset}>Reset sample data</button>
      </div>
    </header>
    <p className="quiet">Build {ws.build}: {builds.find((b) => b.id === ws.build)?.note}</p>
    {error && <p className="error" role="alert">{error}</p>}
    {note && <p className="note" role="status">{note}</p>}

    {open && ws.requirements.some((r) => r.id === open)
      ? <Detail key={open} id={open} ws={ws} ran={ran} busy={busy} setWs={setWs} run={() => run(ws)} attempt={attempt}
          back={() => setOpen(null)} />
      : <>
        <section className={head.ok ? "head ok" : "head"}>
          <h2>{head.main}</h2>
          <p>{head.sub}</p>
          {next && <p className="next">Start with <b>{next.id}</b>: {next.why}.{" "}
            <button className="main" disabled={busy} onClick={() => setOpen(next.id)}>Open {next.id}</button></p>}
        </section>

        <div className="scroll">
          <table className="matrix">
            <thead><tr><th>Requirement</th><th>Test on build {ws.build}</th><th>Broken systems caught</th><th>What the result is worth</th><th /></tr></thead>
            <tbody>{ws.requirements.map((r) => {
              const v = row(r.id);
              const old = outOfDate(ws, ran, r.id);
              const tests = ws.tests.filter((t) => t.requirement === r.id);
              return <tr key={r.id} className={old ? "old" : ""}>
                <td className="req"><b>{r.id}</b><br />{r.text}</td>
                <td data-label={`Test on build ${ws.build}`}>{tests.length === 0 ? "none" : tests.map((t) => {
                  const b = ran?.result.tests.find((x) => x.id === t.id)?.build;
                  return <div key={t.id}>{t.id} {!old && <b className={b?.result === "pass" ? "pass" : "fail"}>
                    {b ? (b.result === "pass" ? "PASS" : b.result === "fail" ? "FAIL" : "NO RUN") : "NO RUN"}</b>}</div>;
                })}</td>
                <td data-label="Broken systems caught">{!old && v && v.tried > 0 && <Strip caught={v.caught} tried={v.tried} />}</td>
                <td data-label="What the result is worth">{old || !v ? <span className="tag stale">Run again</span>
                  : <><span className={`tag ${v.verdict}`}>{LABELS[v.verdict]}</span><div className="why">{v.reason}</div></>}</td>
                <td><button disabled={busy} onClick={() => setOpen(r.id)} aria-label={`Open ${r.id}`}>Open</button></td>
              </tr>;
            })}</tbody>
          </table>
        </div>

        <div className="tools left">
          <button disabled={busy} onClick={strengthenAll}>Add all missing checks</button>
          <button disabled={busy} onClick={() => attempt(async () => saveFile("trace-matrix.csv", await api.download("matrix.csv", ws)))}>Trace matrix (CSV)</button>
          <button disabled={busy} onClick={() => attempt(async () => saveFile("results.xml", await api.download("junit.xml", ws)))}>Results (JUnit XML)</button>
          <button onClick={() => saveFile("workspace.json", new Blob([JSON.stringify(ws, null, 2)], { type: "application/json" }))}>Save workspace</button>
          <label className="file">Open workspace{" "}
            <input type="file" disabled={busy} accept=".json,application/json" onChange={(e) => { openFile(e.target.files?.[0]); e.target.value = ""; }} /></label>
        </div>
        <NewRequirement ws={ws} busy={busy} add={(w, id) => { setWs(w); setOpen(id); run(w); }} />
      </>}
    <footer className="quiet">All requirements, tests and builds are invented. The flight module is a simulator. The server keeps nothing you type: your work stays in this browser.</footer>
  </main>;
}

function Strip({ caught, tried }: { caught: number; tried: number }) {
  return <><span className="strip" aria-hidden="true">{Array.from({ length: tried }, (_, i) => <i key={i} className={i < caught ? "hit" : ""} />)}</span>
    <span className="count">{caught} of {tried}</span></>;
}

function NewRequirement({ ws, busy, add }: { ws: Workspace; busy: boolean; add: (ws: Workspace, id: string) => void }) {
  const [id, setId] = useState("");
  const [text, setText] = useState("");
  const [problem, setProblem] = useState("");
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const r = { id: id.trim(), text: text.trim() };
    const p = requirementProblem(ws, r);
    setProblem(p);
    if (!p) add({ ...ws, requirements: [...ws.requirements, r] }, r.id);
  };
  return <form className="card" onSubmit={submit}>
    <h3>Try your own requirement</h3>
    <p className="quiet">The bench reads six kinds: window overrun, missed deadlines, restart time, message age, queue depth and standby takeover. If a text cannot be tested, it says why. The builds have the ports ATTITUDE and AIRDATA and the queue COMMAND.</p>
    <label>Id<br /><input value={id} onChange={(e) => setId(e.target.value)} placeholder="SYS-400" maxLength={40} /></label>
    <label>Text<br /><textarea rows={2} value={text} onChange={(e) => setText(e.target.value)} maxLength={600}
      placeholder="AIRDATA data shall be marked INVALID when it is 30 ms old or older." /></label>
    <button disabled={busy}>Add requirement</button>
    {problem && <p className="error" role="alert">{problem}</p>}
  </form>;
}
