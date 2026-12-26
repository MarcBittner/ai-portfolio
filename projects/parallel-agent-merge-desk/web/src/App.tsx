import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { Desk as DeskState, Try } from "./AgentBox.tsx";
import { Board } from "./Board.tsx";
import { ClashPanel } from "./ClashPanel.tsx";
import { CodePage, forgetDraft } from "./CodePage.tsx";
import { bits, makePlan } from "./engine.ts";
import { MergeList } from "./MergeList.tsx";
import { reveal } from "./reveal.ts";
import { runSurvey, type Progress } from "./runner.ts";
import { sample } from "./sample.ts";
import type { Survey, Workspace } from "./types.ts";
import { count, headline, mustNote, nameOf } from "./words.ts";

const KEY = "merge-desk-2";
/** `own` is true once the reader ran code of their own. `tries` holds the refused answers, per branch and version. */
interface Saved { ws: Workspace; must: string[]; own: boolean; tries: Record<string, Try[]> }
type Tab = "desk" | "code";
const tabNow = (): Tab => (location.hash === "#code" ? "code" : "desk");

function restore(): Saved {
  try {
    const s = JSON.parse(sessionStorage.getItem(KEY) ?? "") as Saved;
    if (Array.isArray(s.ws.branches) && Array.isArray(s.must) && typeof s.ws.rules === "string" && s.tries) return s;
  } catch { /* nothing saved, or not readable: the sample is as good a start */ }
  return { ws: sample(), must: [], own: false, tries: {} };
}

export function App() {
  const [{ ws, must, own, tries }, setState] = useState(restore);
  const [done, setDone] = useState<{ ws: Workspace; s: Survey; ms: number } | null>(null);
  const [error, setError] = useState("");
  const [progress, setProgress] = useState<Progress | null>(null);
  const [tab, setTab] = useState<Tab>(tabNow);
  const [pending, setPending] = useState(false);
  const [asking, setAsking] = useState<object | null>(null);
  const [resets, setResets] = useState(0);
  const live = useRef(ws);
  live.current = ws;
  const [open, setOpen] = useState<string | null>(null);
  const [round, setRound] = useState(0);

  useEffect(() => {
    try { sessionStorage.setItem(KEY, JSON.stringify({ ws, must, own, tries })); } catch { /* storage full or blocked: the tab still works */ }
  }, [ws, must, own, tries]);

  // The tab is part of the address, so that the browser's back button stays inside the page.
  useEffect(() => {
    const follow = () => { setTab(tabNow()); scrollTo(0, 0); };
    addEventListener("hashchange", follow);
    return () => removeEventListener("hashchange", follow);
  }, []);
  const go = (t: Tab) => { if (t !== tabNow()) location.hash = t; };

  useEffect(() => {
    const stop = new AbortController(), t = performance.now();
    setError(""); setProgress(null);
    runSurvey(ws, stop.signal, setProgress)
      .then((s) => { setDone({ ws, s, ms: performance.now() - t }); setProgress(null); })
      .catch((e: Error) => { if (e.name !== "AbortError") { setDone(null); setError(e.message); setProgress(null); } });
    return () => stop.abort();
  }, [ws, round]);

  const reset = () => {
    if ((own || pending) && !confirm("This removes the code and branches you entered and loads the sample again. Go on?")) return;
    forgetDraft();
    setState({ ws: sample(), must: [], own: false, tries: {} });
    setOpen(null); setAsking(null); setResets((r) => r + 1); go("desk"); scrollTo(0, 0);
  };
  const runDraft = useCallback((next: Workspace, changed: boolean) => {
    if (changed) {
      setState((x) => ({ ws: next, own: true, tries: {}, must: x.must.filter((id) => next.branches.some((b) => b.id === id)) }));
      setAsking(null);
    } else setRound((r) => r + 1);
    setOpen(null); location.hash = "desk"; scrollTo(0, 0);
  }, []);
  const desk: DeskState = {
    tries, asking, setAsking,
    current: () => live.current === ws,
    refuse: (key, t) => setState((x) => ({ ...x, tries: { ...x.tries, [key]: [...(x.tries[key] ?? []), t] } })),
    accept: (branch) => setState((x) => ({ ...x, ws: { ...ws, branches: ws.branches.map((b) => (b.id === branch.id ? branch : b)) } })),
  };
  const toggle = (id: string) => setState((x) => ({ ...x, must: x.must.includes(id) ? x.must.filter((m) => m !== id) : [...x.must, id] }));

  const fresh = done?.ws === ws ? done : null;
  return (
    <>
      <header>
        <p className="brand">Parallel agent merge desk</p>
        <nav>
          <button className={tab === "desk" ? "tab on" : "tab"} aria-current={tab === "desk" ? "page" : undefined} onClick={() => go("desk")}>Merge decision</button>
          <button className={tab === "code" ? "tab on" : "tab"} aria-current={tab === "code" ? "page" : undefined} onClick={() => go("code")}>Code and checks</button>
        </nav>
        <button className="quiet" onClick={reset}>Reset sample data</button>
      </header>
      <main>
        <div hidden={tab !== "code"}><CodePage key={resets} ws={ws} apply={runDraft} onPending={setPending} /></div>
        {tab === "desk" && (
          <>
            {pending && <p className="pending">Your changes under Code and checks are not in this result yet. <button className="link" onClick={() => go("code")}>Go there to run them</button></p>}
            {error && <div className="stopbox" role="alert"><h1>The checks were stopped</h1><p>{error}</p>
              <p><button onClick={() => setRound((r) => r + 1)}>Run again</button> <button className="quiet" onClick={() => go("code")}>Open the code</button></p></div>}
            {!error && !fresh && !done && <Waiting p={progress} />}
            {!error && done && <Desk key={resets} {...done} desk={desk} own={own} busy={!fresh} must={must} toggle={toggle} open={open} setOpen={setOpen} toCode={() => go("code")} />}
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
  open: string | null; setOpen: (key: string) => void; desk: DeskState; own: boolean; toCode: () => void;
}

function Desk({ ws, s, ms, busy, must, toggle, open, setOpen, desk, own, toCode }: DeskProps) {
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
  const redAlone = s.faults.filter((f) => f?.kind === "red").length;
  const going = bits(plan.mask).length, n = ws.branches.length, lands = s.queue;
  const note = mustNote(ws, s, mustMask);
  return (
    <div className={busy ? "busy" : undefined} aria-busy={busy}>
      <section className="lead">
        <p className="who">For the engineering lead who answers for what a team of coding agents ships. This page merges their branches in each
          combination, runs the checks, and says which can go to main today.</p>
        <h1>{headline(n, redAlone, bits(able).length, s.together.reds.length, s.together.reds[0]?.owner === "git")}</h1>
        <p className="answer">
          {!able ? <>Each one goes back to its agent first. See what is wrong with it below.</> : plan.possible
            ? <><b>Merge {going === n ? `all ${n}` : going} today{going === n ? "." : `, hold ${n - going}.`}</b>{" "}
              {going < n && "Send the others back to their agents with the example that failed. "}{note}</>
            : <><b className="bad">No set holds what you marked.</b> {note}</>}
        </p>
        {(s.clashes.length > 0 || going < n) && <p className="acts"><button className="go" onClick={reveal}>See what goes wrong</button></p>}
        {!own && <p className="small">Sample data: the online clinic, its code, its patients and the agents' branches are invented.</p>}
      </section>
      <div className="split">
        <div>
          <Board ws={ws} s={s} plan={plan} must={must} toggle={toggle} open={open} setOpen={setOpen} />
          {bits(able).length > 1 && <p className="small">
            {count(s.runs.size, "combination")} of the {count(bits(able).length, "branch", "branches")} that passed alone, merged and checked in this browser tab in {(ms / 1000).toFixed(1)} seconds.
            {plan.equal > 1 && ` ${plan.equal} sets of ${going} pass; this one has the fewest changed lines.`}
            {lands !== plan.mask && plan.possible && ` A merge queue that takes the branches in this order would land ${nameOf(ws, lands & able) || "none of them"}${lands & ~able ? `, and also ${nameOf(ws, lands & ~able)}, which proves nothing` : ""}.`}
          </p>}
        </div>
        <ClashPanel ws={ws} s={s} plan={plan} must={mustMask} open={open} setOpen={setOpen} desk={desk} busy={busy} />
      </div>
      {plan.possible && going > 0 && <MergeList ws={ws} s={s} plan={plan} />}
    </div>
  );
}
