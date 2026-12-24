import { useEffect, useMemo, useRef, useState } from "react";
import { commit, nextLaunch, triedNotes } from "./core/cycle";
import type { Review } from "./core/cycle";
import { diagnose } from "./core/model";
import { buildPlan, comparePlans } from "./core/plan";
import type { Plan, WorkItem } from "./core/types";
import { allWork, evaluateAll, findWork } from "./core/work";
import { DataView } from "./DataView";
import { ListView } from "./ListView";
import { ResultsView } from "./ResultsView";
import { fresh, keep, load, restore } from "./state";
import type { State } from "./state";

type Tab = "list" | "results" | "data";

export function App() {
  const [state, setState] = useState<State>(restore);
  const [tab, setTab] = useState<Tab>("list");
  const [note, setNote] = useState<{ label: string; focus?: string; before: Plan } | null>(null);
  const [kept, setKept] = useState(true);
  const [round, setRound] = useState(0);
  const top = useRef<HTMLDivElement>(null);
  useEffect(() => setKept(keep(state)), [state]);

  const loaded = useMemo(() => load(state.texts), [state.texts]);
  const { settings, edits, requests, tried } = state;
  const diagnosis = useMemo(() => diagnose(loaded.data, settings), [loaded, settings]);
  const plan = useMemo(() => {
    const work = allWork(findWork(diagnosis), requests).map((w) => ({ ...w, wording: edits[w.id]?.wording ?? w.wording, hours: edits[w.id]?.hours }));
    return buildPlan(evaluateAll(work, diagnosis, settings, tried), settings.caps, settings.batchBelow);
  }, [diagnosis, requests, edits, settings, tried]);

  const change = (label: string, f: (s: State) => State, focus?: string) => {
    setNote({ label, focus, before: plan });
    setState(f);
  };
  const go = (t: Tab) => {
    setTab(t);
    top.current?.scrollIntoView({ block: "start" });
  };
  const reset = () => {
    setState(fresh());
    setNote(null);
    setRound((r) => r + 1);
    go("list");
  };

  return (
    <div ref={top}>
      <header className="bar">
        <strong>Organic search priority desk</strong>
        <nav aria-label="Screens">
          {([["list", "Ranked list"], ["results", "Results"], ["data", "Your data"]] as const).map(([id, name]) => (
            <button key={id} className="tab" aria-current={tab === id ? "page" : undefined} onClick={() => go(id)}>{name}</button>
          ))}
        </nav>
        <button onClick={reset}>Reset sample data</button>
      </header>
      <main key={round}>
        {!kept && <p className="notice">This export is too large for the browser to keep. It is gone if you reload the page.</p>}
        {tab === "list" && (
          <ListView
            state={state} plan={plan} d={diagnosis} notes={loaded.notes}
            note={note && { ...note, moves: comparePlans(note.before, plan) }} clearNote={() => setNote(null)} change={change}
            onCommit={() => {
              setState((s) => ({ ...s, commitment: commit(plan, diagnosis, s.settings.launchBy), after: null }));
              setNote(null);
              go("results");
            }}
            onReopen={() => setState((s) => ({ ...s, commitment: null, after: null }))}
            onResults={() => go("results")}
          />
        )}
        {tab === "results" && (
          <ResultsView
            state={state} data={loaded.data} setAfter={(after) => setState((s) => ({ ...s, after }))} onList={() => go("list")}
            onNext={(r: Review, texts, shipped: WorkItem[]) => {
              const done = new Set(shipped.map((w) => w.id));
              const launch = state.commitment!.dates.launch;
              setNote(null);
              setState((s) => ({
                ...s, texts, commitment: null, after: null, last: r,
                tried: { ...s.tried, ...triedNotes(r, launch) },
                requests: s.requests.filter((w) => !done.has(w.id)),
                edits: Object.fromEntries(Object.entries(s.edits).filter(([id]) => !done.has(id))),
                settings: { ...s.settings, rates: r.rates, launchBy: nextLaunch(launch), curLabel: r.label },
              }));
              go("list");
            }}
          />
        )}
        {tab === "data" && (
          <DataView state={state} curve={diagnosis.curve} notes={loaded.notes}
            onLoad={(next) => { setState(next); setNote(null); setRound((r) => r + 1); go("list"); }} />
        )}
      </main>
      <footer>Sample brand, pages, searches and figures are invented. Rows you paste are read in this browser tab and never sent. The readout sends only totals and work titles.</footer>
    </div>
  );
}
