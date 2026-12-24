import { useCallback, useEffect, useRef, useState } from "react";
import { call } from "./api";
import { Bench } from "./Bench";
import { OwnRun } from "./OwnRun";
import { Review } from "./Review";
import type { Case, Gate, OwnLine, State, Suite } from "./types";
import { restore, START } from "./view";

const KEY = "resume-rewrite-fact-gate";
type Tab = "gate" | "own" | "line";
export type Draft = { resume: string; job: string; text: string; line: number | null };

const load = () => { try { return restore(localStorage.getItem(KEY)); } catch { return START; } };

export function App() {
  const [suite, setSuite] = useState<Suite>();
  const [gate, setGate] = useState<{ result: Gate; of: State }>();
  const [state, setState] = useState<State>(load);
  const [tab, setTab] = useState<Tab>("gate");
  const [draft, setDraft] = useState<Draft>();
  const [error, setError] = useState("");
  const [round, setRound] = useState(0);
  const latest = useRef(0);

  useEffect(() => {
    call<Suite>("suite").then((s) => {
      setSuite(s);
      const c = s.cases[0];
      setDraft((d) => d ?? { resume: c.resume, job: c.job, text: "Led the move of 40 services to Kubernetes with Terraform", line: 0 });
    }).catch((e) => setError(e.message));
  }, [round]);

  useEffect(() => {
    try { localStorage.setItem(KEY, JSON.stringify(state)); } catch { /* private window: the session just is not kept */ }
    const n = ++latest.current;
    call<Gate>("gate", state).then((g) => { if (n === latest.current) { setGate({ result: g, of: state }); setError(""); } })
      .catch((e) => { if (n === latest.current) setError(e.message); });
  }, [state, round]);

  const change = useCallback((part: Partial<State>) => setState((s) => ({ ...s, ...part })), []);
  const release = async () => {
    try {
      change(await call<Partial<State>>("release", state));
    } catch (e) { setError((e as Error).message); }
  };
  const reset = () => { setState(START); setDraft(undefined); setTab("gate"); setRound((r) => r + 1); };
  const useOwn = (own: OwnLine[]) => {
    setState((s) => ({
      ...s, own, run: "own", guard: false, ...(s.live_run === "own" && { live_run: START.live_run, live_guard: START.live_guard }),
      labels: Object.fromEntries(Object.entries(s.labels).filter(([k]) => !k.startsWith("own:"))),
    }));
    setTab("gate");
  };
  const openLine = (c: Case, text: string, line: number) => { setDraft({ resume: c.resume, job: c.job, text, line }); setTab("line"); scrollTo(0, 0); };

  return <>
    <header className="top">
      <div className="wrap bar">
        <strong>Resume rewrite fact gate</strong>
        <nav>
          {([["gate", "Release decision"], ["own", "Bring your own run"], ["line", "Check one line"]] as const).map(([id, name]) =>
            <button key={id} className="tab" aria-current={tab === id ? "page" : undefined} onClick={() => setTab(id)}>{name}</button>)}
        </nav>
        <button className="quiet" onClick={reset}>Reset sample data</button>
      </div>
    </header>
    <main className="wrap">
      {error && <p className="error" role="alert">{error} <button className="quiet" onClick={() => setRound((r) => r + 1)}>Try again</button></p>}
      {!suite || !gate ? !error && <p>Checking the test set…</p> : <>
        {tab === "gate" && <Review suite={suite} gate={gate.result} of={gate.of} state={state} change={change} release={release} openLine={openLine} />}
        {tab === "own" && <OwnRun suite={suite} useOwn={useOwn} />}
        {tab === "line" && draft && <Bench draft={draft} setDraft={setDraft} suite={suite} watch={state.watch} />}
      </>}
    </main>
    <footer className="wrap">All people, employers, jobs, outputs and prices are invented. Your decisions stay in this browser.</footer>
  </>;
}
