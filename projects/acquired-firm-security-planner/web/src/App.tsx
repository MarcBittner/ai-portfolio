import { useEffect, useMemo, useState } from "react";
import { Answer } from "./Answer";
import { type Best, type Plan, type Remedy, bestOrder, remedies, run } from "./engine";
import { planProblems } from "./list";
import { OwnData } from "./OwnData";
import { sample } from "./sample";
import { Timeline } from "./Timeline";
import { ThisWeek, WhatIf } from "./Week";
import { Note, Ways } from "./Ways";

export interface State { plan: Plan; order: string[]; rate: number }
export interface Searched { key: string; best: Best; ways: Remedy[]; before: { files: number; firms: number; late: number } | null }

const KEY = "firm-planner-1";
const fresh = (): State => { const plan = sample(); return { plan, order: plan.firms.map((f) => f.id), rate: 165 }; };
const keyOf = (s: State): string => JSON.stringify([s.plan, s.order]);

function load(): State {
  try {
    const s = JSON.parse(sessionStorage.getItem(KEY) ?? "") as State;
    const same = s.order.length === s.plan.firms.length && s.plan.firms.every((f) => s.order.includes(f.id));
    if (same && !planProblems(s.plan).length) return s;
  } catch { /* nothing saved, or saved by an older version */ }
  return fresh();
}

export function App() {
  const [state, setState] = useState<State>(load);
  const [past, setPast] = useState<State[]>([]);
  const [searched, setSearched] = useState<Searched | null>(null);
  const [busy, setBusy] = useState(false);
  const [version, setVersion] = useState(0);

  const problems = useMemo(() => planProblems(state.plan), [state.plan]);
  const out = useMemo(() => (problems.length ? null : run(state.plan, state.order)), [state.plan, state.order, problems]);
  const found = searched?.key === keyOf(state) ? searched : null;

  useEffect(() => {
    if (problems.length) return;
    try { sessionStorage.setItem(KEY, JSON.stringify(state)); } catch { /* private window: the plan lives until reload */ }
  }, [state, problems]);

  const change = (next: Partial<State>) => {
    setPast((p) => [...p.slice(-49), state]);
    setState({ ...state, ...next });
  };
  const undo = () => {
    const last = past[past.length - 1];
    if (!last) return;
    setPast(past.slice(0, -1));
    setState(last);
    setVersion(version + 1);
  };
  const reset = () => {
    setPast([]);
    setState(fresh());
    setSearched(null);
    setVersion(version + 1);
  };
  const search = () => {
    if (!out || busy) return;
    setBusy(true);
    // Lets the button show that it works before the search takes the thread.
    setTimeout(() => {
      const best = bestOrder(state.plan, state.order);
      const next = { ...state, order: best.order };
      const moved = best.order.join() !== state.order.join();
      if (moved) setPast((p) => [...p.slice(-49), state]);
      setState(next);
      setSearched({ key: keyOf(next), best, ways: remedies(state.plan, best.order), before: moved ? { files: out.belowFiles, firms: out.belowFirms.length, late: out.latePromises.length } : null });
      setBusy(false);
    }, 30);
  };
  const take = (r: Remedy) => {
    const next = { ...state, plan: r.plan, order: r.order };
    if (!out || busy) return;
    setPast((p) => [...p.slice(-49), state]);
    setState(next);
    setVersion(version + 1);
    setBusy(true);
    setTimeout(() => {
      const best = bestOrder(r.plan, r.order);
      setSearched({ key: keyOf(next), best: { ...best, order: r.order }, ways: remedies(r.plan, r.order), before: { files: out.belowFiles, firms: out.belowFirms.length, late: out.latePromises.length } });
      setBusy(false);
    }, 30);
  };

  return (
    <main>
      <header>
        <div>
          <h1>Which new firm do we secure first?</h1>
          <p className="lead">For the head of security in a group that keeps buying accounting firms. Every new firm needs the same floor of controls, the team is small, and once busy season starts nobody may change how its staff sign in. This page works out who gets the hours, who cannot make it, and what would change that. The firms are invented.</p>
        </div>
        <div className="row">
          <button onClick={undo} disabled={!past.length || busy}>Undo</button>
          <button onClick={reset} disabled={busy}>Reset sample data</button>
        </div>
      </header>

      {!out ? (
        <section className="answer stop" role="alert">
          <h2>The plan cannot be worked out yet</h2>
          <ul>{problems.slice(0, 8).map((p) => <li key={p}>{p}</li>)}</ul>
          <p>Correct the field below, or press <b>Undo</b>.</p>
        </section>
      ) : (
        <>
          <Answer state={state} out={out} found={found} busy={busy} onSearch={search} />
          <Timeline state={state} out={out} onOrder={(order) => change({ order })} />
          <WhatIf state={state} onPlan={(plan) => change({ plan })} />
          <Ways state={state} out={out} found={found} busy={busy} onTake={take} onRate={(rate) => setState({ ...state, rate })} />
          <div className="two">
            <ThisWeek plan={state.plan} out={out} />
            <Note plan={state.plan} out={out} />
          </div>
        </>
      )}
      <OwnData key={version} state={state} onChange={change} />
    </main>
  );
}
