import { useCallback, useEffect, useMemo, useState } from "react";
import { Board } from "./Board.tsx";
import { ClashPanel } from "./ClashPanel.tsx";
import { CodePage } from "./CodePage.tsx";
import { bits, makePlan, queue } from "./engine.ts";
import { MergeList } from "./MergeList.tsx";
import { runSurvey, type Progress } from "./runner.ts";
import { sample } from "./sample.ts";
import type { Branch, Survey, Workspace } from "./types.ts";
import { count, headline, mustNote, nameOf } from "./words.ts";

const KEY = "merge-desk-1";
interface Saved { ws: Workspace; must: string[] }

function restore(): Saved {
  try {
    const s = JSON.parse(sessionStorage.getItem(KEY) ?? "") as Saved;
    if (Array.isArray(s.ws.branches) && Array.isArray(s.must) && typeof s.ws.rules === "string") return s;
  } catch { /* nothing saved, or not readable: the sample is as good a start */ }
  return { ws: sample(), must: [] };
}

export function App() {
  const [{ ws, must }, setState] = useState(restore);
  const [done, setDone] = useState<{ ws: Workspace; s: Survey; ms: number } | null>(null);
  const [error, setError] = useState("");
  const [progress, setProgress] = useState<Progress | null>(null);
  const [tab, setTab] = useState<"desk" | "code">("desk");
  const [open, setOpen] = useState<string | null>(null);
  const [round, setRound] = useState(0);

  useEffect(() => {
    try { sessionStorage.setItem(KEY, JSON.stringify({ ws, must })); } catch { /* storage full or blocked: the tab still works */ }
  }, [ws, must]);

  useEffect(() => {
    const stop = new AbortController(), t = performance.now();
    setError(""); setProgress(null);
    runSurvey(ws, stop.signal, setProgress)
      .then((s) => { setDone({ ws, s, ms: performance.now() - t }); setProgress(null); })
      .catch((e: Error) => { if (e.name !== "AbortError") { setDone(null); setError(e.message); setProgress(null); } });
    return () => stop.abort();
  }, [ws, round]);

  const reset = () => { setState({ ws: sample(), must: [] }); setOpen(null); setRound((r) => r + 1); setTab("desk"); };
  const setWs = useCallback((next: Workspace) => setState((x) => ({ ws: next, must: x.must.filter((id) => next.branches.some((b) => b.id === id)) })), []);
  const accept = (branch: Branch) => setWs({ ...ws, branches: ws.branches.map((b) => (b.id === branch.id ? branch : b)) });
  const toggle = (id: string) => setState((x) => ({ ...x, must: x.must.includes(id) ? x.must.filter((m) => m !== id) : [...x.must, id] }));

  const fresh = done?.ws === ws ? done : null;
  return (
    <>
      <header>
        <p className="brand">Parallel agent merge desk</p>
        <nav>
          <button className={tab === "desk" ? "tab on" : "tab"} onClick={() => setTab("desk")}>Merge decision</button>
          <button className={tab === "code" ? "tab on" : "tab"} onClick={() => setTab("code")}>Code and checks</button>
        </nav>
        <button className="quiet" onClick={reset}>Reset sample data</button>
      </header>
      <main>
        {tab === "code" ? <CodePage ws={ws} apply={(next) => { setWs(next); setTab("desk"); setOpen(null); scrollTo(0, 0); }} /> : (
          <>
            {error && <div className="stopbox" role="alert"><h1>The checks were stopped</h1><p>{error}</p>
              <p><button onClick={() => setRound((r) => r + 1)}>Run again</button> <button className="quiet" onClick={() => setTab("code")}>Open the code</button></p></div>}
            {!error && !fresh && !done && <Waiting p={progress} />}
            {!error && done && <Desk {...done} busy={!fresh} must={must} toggle={toggle} open={open} setOpen={setOpen} accept={accept} toCode={() => setTab("code")} />}
          </>
        )}
      </main>
    </>
  );
}

const Waiting = ({ p }: { p: Progress | null }) => (
  <div className="lead"><h1>Merging the branches in each combination and running the checks…</h1>
    <p>{p ? `${p.done} of ${p.all} combinations` : "Starting"}</p></div>
);

interface DeskProps {
  ws: Workspace; s: Survey; ms: number; busy: boolean; must: string[]; toggle: (id: string) => void;
  open: string | null; setOpen: (key: string) => void; accept: (b: Branch) => void; toCode: () => void;
}

function Desk({ ws, s, ms, busy, must, toggle, open, setOpen, accept, toCode }: DeskProps) {
  const mustMask = useMemo(() => ws.branches.reduce((m, b, i) => (must.includes(b.id) ? m | (1 << i) : m), 0), [ws, must]);
  const plan = useMemo(() => makePlan(ws, s, mustMask), [ws, s, mustMask]);
  if (s.baseReds.length) {
    return <div className="stopbox"><h1>The shared code is red before any branch is merged</h1>
      <ul>{s.baseReds.map((r) => <li key={r.check}><b>{r.check}.</b> {r.why}</li>)}</ul>
      <p>No branch can be judged until that is repaired. <button onClick={toCode}>Open the code</button></p></div>;
  }
  if (!ws.branches.length) {
    return <div className="stopbox"><h1>There is no branch yet</h1><p>Add the branches your agents sent back. <button onClick={toCode}>Open the code</button></p></div>;
  }
  const able = s.faults.reduce((m, f, i) => (f ? m : m | (1 << i)), 0);
  const all = s.runs.get(able)!;
  const redAlone = s.faults.filter((f) => f?.kind === "red").length;
  const going = bits(plan.mask).length, n = ws.branches.length, lands = queue(ws, s);
  const note = mustNote(ws, s, mustMask);
  return (
    <div className={busy ? "busy" : undefined} aria-busy={busy}>
      <section className="lead">
        <p className="who">For the lead whose coding agents work side by side and each report "done"</p>
        <h1>{headline(n, redAlone, bits(able).length, all.reds.length)}</h1>
        <p className="answer">
          {!able ? <>Each one goes back to its agent first. See what is wrong with it below.</> : plan.possible
            ? <><b>Merge {going === n ? `all ${n}` : going} today{going === n ? "." : `, hold ${n - going}.`}</b>{" "}
              {going < n && "The rest goes back to its agent with the example that failed. "}{note}</>
            : <><b className="bad">No set holds what you marked.</b> {note}</>}
        </p>
      </section>
      <div className="split">
        <div>
          <Board ws={ws} s={s} plan={plan} must={must} toggle={toggle} open={open} setOpen={setOpen} />
          <p className="small">
            {count(s.runs.size, "combination")} merged and checked in this browser tab in {(ms / 1000).toFixed(1)} seconds.
            {plan.equal > 1 && ` ${plan.equal} sets of ${going} pass; this one has the fewest changed lines.`}
            {lands !== plan.mask && plan.possible && ` A merge queue, in order of arrival, would land ${count(bits(lands).length, "branch", "branches")}: ${nameOf(ws, lands)}.`}
          </p>
        </div>
        <ClashPanel ws={ws} s={s} plan={plan} open={open} setOpen={setOpen} accept={accept} busy={busy} />
      </div>
      {plan.possible && going > 0 && <MergeList ws={ws} s={s} plan={plan} />}
    </div>
  );
}
