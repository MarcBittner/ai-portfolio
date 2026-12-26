import { useEffect, useMemo, useRef, useState } from "react";
import { Answer } from "./Answer";
import { type Best, type Plan, type Remedy, run } from "./engine";
import { planProblems } from "./list";
import { OwnData } from "./OwnData";
import { sample } from "./sample";
import { Timeline } from "./Timeline";
import { ThisWeek, WhatIf } from "./Week";
import { Note, Ways } from "./Ways";
import type { Ask, Told } from "./worker";

export interface State { plan: Plan; order: string[]; rate: number }
export interface Searched { key: string; best: Best; ways: Remedy[] | null; before: { files: number; firms: number; late: number } | null }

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
  const [failed, setFailed] = useState(false);
  const [version, setVersion] = useState(0);
  const worker = useRef<Worker | null>(null);

  const problems = useMemo(() => planProblems(state.plan), [state.plan]);
  const out = useMemo(() => (problems.length ? null : run(state.plan, state.order)), [state.plan, state.order, problems]);
  const found = searched?.key === keyOf(state) ? searched : null;

  useEffect(() => {
    if (problems.length) return;
    try { sessionStorage.setItem(KEY, JSON.stringify(state)); } catch { /* private window: the plan lives until reload */ }
  }, [state, problems]);

  /** Ends a search that the visitor has overtaken. */
  const stop = () => {
    worker.current?.terminate();
    worker.current = null;
    setBusy(false);
    setFailed(false);
  };
  useEffect(() => () => worker.current?.terminate(), []);

  const change = (next: Partial<State>) => {
    stop();
    setPast((p) => [...p.slice(-49), state]);
    setState({ ...state, ...next });
  };
  const undo = () => {
    const last = past[past.length - 1];
    if (!last) return;
    stop();
    setPast(past.slice(0, -1));
    setState(last);
    setVersion(version + 1);
  };
  const reset = () => {
    stop();
    setPast([]);
    setState(fresh());
    setSearched(null);
    setVersion(version + 1);
  };
  /** Finds the best order of the plan, shows it, then works out what else could help. */
  const search = (plan: Plan, order: string[], always: boolean) => {
    if (!out || busy) return;
    const before = { files: out.belowFiles, firms: out.belowFirms.length, late: out.latePromises.length };
    stop();
    setBusy(true);
    const w = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
    worker.current = w;
    w.onerror = () => { stop(); setFailed(true); };
    w.onmessage = (e: MessageEvent<Told>) => {
      const told = e.data;
      if ("ways" in told) {
        setSearched((s) => s && { ...s, ways: told.ways });
        w.terminate();
        return;
      }
      const moved = always || told.best.order.join() !== order.join();
      if (moved) setPast((p) => [...p.slice(-49), state]);
      const next = { plan, order: told.best.order };
      setState((s) => ({ ...s, ...next }));
      setSearched({ key: keyOf({ ...state, ...next }), best: told.best, ways: null, before: moved ? before : null });
      if (always) setVersion((v) => v + 1);
      setBusy(false);
    };
    const ask: Ask = { plan, order };
    w.postMessage(ask);
  };

  return (
    <main>
      <header>
        <div>
          <h1>Which new firm do we secure first?</h1>
          <p className="lead">For the head of security in a group that buys accounting firms. Each new firm must reach the same security floor before its busy season, because then nobody may change how staff sign in. The team is small. Press <b>Find the best order</b> to see who gets the hours first, who cannot make it, and what would change that. The firms are invented.</p>
        </div>
        <div className="row">
          <button onClick={undo} disabled={!past.length}>Undo</button>
          <button onClick={reset}>Reset sample data</button>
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
          <Answer state={state} out={out} found={found} busy={busy} failed={failed} onSearch={() => search(state.plan, state.order, false)} />
          <Timeline state={state} out={out} onOrder={(order) => change({ order })} />
          <WhatIf state={state} onPlan={(plan) => change({ plan })} />
          <Ways state={state} out={out} found={found} busy={busy} onTake={(r) => search(r.plan, r.order, true)} onRate={(rate) => setState({ ...state, rate })} />
          <div className="two">
            <ThisWeek plan={state.plan} out={out} />
            <Note plan={state.plan} out={out} rate={state.rate} />
          </div>
        </>
      )}
      <OwnData key={version} state={state} onChange={change} />
    </main>
  );
}
