import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, evaluate, PARTS, type Inputs, type Part, type Plan, type Result, type Tables, type Tip } from "./api";
import { OwnData } from "./OwnData";
import { OwnerWeek } from "./OwnerWeek";
import { Parts } from "./Parts";
import { Rollout } from "./Rollout";
import { Teams } from "./Teams";
import { join, mustPass, NAME, plural, PROPOSAL } from "./words";

const START: Inputs = { tables: null, plan: PROPOSAL, owner: 5, request: 4 };
const KEY = "shared-rag-pattern-desk-1";

function saved(): Inputs {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) ?? "null");
    return s?.plan?.changes && PARTS.every((p) => s.plan[p]?.mode) ? { ...START, ...s } : START;
  } catch { return START; }
}

export const goTo = (id: string) =>
  requestAnimationFrame(() => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" }));

export function App() {
  const [inputs, setInputs] = useState<Inputs>(saved);
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);
  const turn = useRef(0);

  const test = useCallback(async (next: Inputs) => {
    const mine = ++turn.current;
    setBusy(true);
    try {
      const r = await evaluate(next);
      if (mine !== turn.current) return;
      setResult(r); setError(null);
      try { localStorage.setItem(KEY, JSON.stringify(next)); } catch { /* storage is full or off: the page still works */ }
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
    } finally {
      if (mine === turn.current) setBusy(false);
    }
  }, []);

  useEffect(() => { void test(inputs); }, []); // eslint-disable-line

  const change = (part: Partial<Inputs>) => { const next = { ...inputs, ...part }; setInputs(next); void test(next); };
  const setPart = (p: Part, choice: Plan[Part]) => change({ plan: { ...inputs.plan, [p]: choice } });
  const ask = (team: string, tip: Tip) => {
    const own = { ...inputs.plan.changes[team], [tip.part]: tip.to };
    change({ plan: { ...inputs.plan, changes: { ...inputs.plan.changes, [team]: own } } });
  };
  const withdraw = (team: string, p: Part) => {
    const { [p]: _, ...rest } = inputs.plan.changes[team] ?? {};
    change({ plan: { ...inputs.plan, changes: { ...inputs.plan.changes, [team]: rest } } });
  };
  const reset = () => { setOpen(null); setEditing(false); setInputs(START); void test(START); window.scrollTo({ top: 0 }); };
  const useTables = async (tables: Tables): Promise<ApiError | null> => {
    const next = { ...inputs, tables, plan: { ...inputs.plan, changes: {} } };
    try { await evaluate(next); } catch (e) { return e as ApiError; }
    setInputs(next); setOpen(null); setEditing(false); void test(next); window.scrollTo({ top: 0 });
    return null;
  };
  const show = (team: string) => { setOpen(team); goTo("answers"); };

  return (
    <main>
      <header>
        <div>
          <h1>Shared RAG pattern desk</h1>
          <p>Your AI engineers sit in different product teams, and each built its own RAG lookup. Decide which parts become
            shared and which stay with the team, before anyone moves.</p>
        </div>
        <div className="row">
          <button onClick={reset}>Reset sample data</button>
          <button onClick={() => { setEditing(!editing); if (!editing) goTo("own-data"); }}>
            {editing ? "Close your own teams" : "Use your own teams"}</button>
        </div>
      </header>
      {error && <div className="error" role="alert">{error} <button onClick={() => void test(inputs)}>Try again</button></div>}
      {!result && !error && <p>Testing every team's questions…</p>}
      {result && <>
        <Verdict r={result} busy={busy} label={inputs.tables ? "Your own teams, with this plan" : JSON.stringify(inputs.plan) === JSON.stringify(PROPOSAL) ? "The proposal on your desk: one lookup for five teams" : "The proposal, with your changes"} show={show} />
        <Parts r={result} plan={inputs.plan} setPart={setPart} />
        <Teams r={result} plan={inputs.plan} open={open} setOpen={setOpen} show={show} setPart={setPart} ask={ask} withdraw={withdraw} />
        <OwnerWeek r={result} owner={inputs.owner} request={inputs.request} change={change} />
        <Rollout r={result} inputs={inputs} show={show} />
      </>}
      {(editing || (error && !result)) && <OwnData tables={inputs.tables} apply={useTables} />}
      <footer>The teams, pages, questions and hours in the sample are invented. Your tables stay in this browser and are
        sent only to be tested. The server does not store them.</footer>
    </main>
  );
}

function Verdict({ r, busy, label, show }: { r: Result; busy: boolean; label: string; show: (t: string) => void }) {
  const h = r.headline;
  const bad = r.teams.filter((t) => t.verdict === "stop" || t.verdict === "worse");
  const title = {
    stop: "Do not roll this out yet", bottleneck: "The answers hold, but the owner becomes the bottleneck",
    go: "Ready to roll out, in the order below", nothing: "Nothing is shared, so every fix is made team by team",
  }[h.code];
  const trend = h.plan > h.own ? `up from ${h.own}` : h.plan < h.own ? `down from ${h.own}` : "the same as today";
  return (
    <section className={`verdict ${h.code}`} aria-live="polite" aria-busy={busy}>
      <div className="tag">{busy ? "Testing again…" : label}</div>
      <h2>{title}</h2>
      <p>All teams together: <b>{h.plan} of {h.total}</b> test questions right, {trend}.
        {bad.length > 0 && h.plan >= h.own && " That total hides the trouble:"}</p>
      <ul>
        {bad.map((t) => (
          <li key={t.team}><span>
            <b>{t.team}</b> {t.planRight === t.ownRight ? `stays at ${t.ownRight}` : `goes from ${t.ownRight} to ${t.planRight}`} of {t.total}.
            {t.mustFailing > 0 && ` ${mustPass(t)}`}</span>
            <button className={t === bad[0] ? "main" : ""} onClick={() => show(t.team)}>{t.broken ? "Show what breaks" : "Show answers"}</button>
          </li>))}
        {r.replay.overloaded && <li><span><b>The owner of the shared part falls behind.</b> {plural(r.replay.requests, "change request")} in
          12 weeks, {r.replay.longest_wait > 0 && <>the longest waits {plural(r.replay.longest_wait, "week")}{r.replay.unfinished > 0 && ", "}</>}
          {r.replay.unfinished > 0 && `${r.replay.unfinished} not done at the end`}.</span></li>}
        {h.code === "go" && <li><span>Shared: <b>{join(r.shared.map((p) => NAME[p].toLowerCase()))}</b>. The owner
          gets {plural(r.replay.requests, "request")} a quarter and no team waits longer than {plural(Math.max(1, r.replay.longest_wait), "week")}.</span>
          <button className="main" onClick={() => goTo("rollout")}>See who moves first</button></li>}
        {h.code === "go" && r.teams.filter((t) => t.broken > 0).map((t) => (
          <li key={t.team}><span><b>{t.team}</b> gains {t.fixed} and still loses {plural(t.broken, "answer")}.</span>
            <button onClick={() => show(t.team)}>Show what breaks</button></li>))}
        {h.code === "go" && h.few.length > 0 && <li><span><b>{join(h.few)}</b> {h.few.length > 1 ? "have" : "has"} fewer than 10 test questions. That is too little to judge.</span></li>}
        {h.code === "nothing" && bad.length === 0 && <li><span>Pick at least one part to share.</span></li>}
      </ul>
    </section>
  );
}
