import { useCallback, useEffect, useRef, useState } from "react";
import { Refused, check, loadSample } from "./api";
import { EMPTY, ready } from "./draft";
import { Files } from "./Files";
import { PlanView } from "./PlanView";
import { Verdict } from "./Verdict";
import { WayBack } from "./WayBack";
import { Workspaces } from "./Workspaces";
import type { Draft, Result } from "./types";

export function App() {
  const [draft, setDraft] = useState<Draft | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [problem, setProblem] = useState<{ text: string; retry: boolean } | null>(null);
  const [checked, setChecked] = useState<Draft | null>(null);
  const [selected, setSelected] = useState("");
  const [busy, setBusy] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const delay = useRef(0);

  const reset = useCallback(async () => {
    setProblem(null);
    setBusy(true);
    try {
      const sample = await loadSample();
      delay.current = 0;
      setDraft(sample);
      setSelected("identity-prod");
    } catch {
      setProblem({ text: "The server does not answer.", retry: true });
    } finally {
      setBusy(false);
    }
  }, []);
  useEffect(() => { void reset(); }, [reset]);

  useEffect(() => {
    if (!draft) return;
    if (!ready(draft)) { setResult(null); setProblem(null); return; }
    const abort = new AbortController();
    const timer = setTimeout(async () => {
      setBusy(true);
      try {
        const next = await check(draft, abort.signal);
        setResult(next);
        setChecked(draft);
        setProblem(null);
      } catch (e) {
        if (abort.signal.aborted) return;
        setProblem(e instanceof Refused
          ? { text: e.message, retry: false }
          : { text: "The server does not answer. Your files are still here.", retry: true });
      } finally {
        if (!abort.signal.aborted) setBusy(false);
      }
    }, delay.current);
    return () => { clearTimeout(timer); abort.abort(); };
  }, [draft, attempt]);

  // Buttons are checked at once, typing after a pause.
  const change = (next: Draft, typing = false) => { delay.current = typing ? 500 : 0; setDraft(next); };
  const plan = useRef<HTMLDivElement>(null);
  const open = (name: string) => {
    setSelected(name);
    // On a narrow screen the plan is below the table, out of sight.
    if (window.innerWidth <= 900) plan.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  };
  const workspace = result?.workspaces.find((w) => w.name === selected) ?? result?.workspaces[0];

  return (
    <main>
      <header className="top">
        <span className="brand">Shared module release gate</span>
        <span className="spacer" />
        <button className="quiet" onClick={() => { change(EMPTY); setSelected(""); }}>Start empty</button>
        <button className="quiet" onClick={reset}>Reset sample data</button>
      </header>
      <p className="intro">
        For the platform team behind a shared Terraform module. See what the next version would destroy in every
        workspace that calls it, add the missing <code>moved</code> blocks, and choose a safe version number.
      </p>
      {problem && (
        <div className="problem" role="alert">
          <strong>{problem.text.replace(/\.?$/, ".")}</strong>
          {result && !problem.retry && <span> The answer below is for the last version that could be read.</span>}
          {problem.retry && (
            <button onClick={() => (draft ? setAttempt(attempt + 1) : void reset())}>Try again</button>
          )}
        </div>
      )}
      {!draft && !problem && <p className="loading">Loading the sample release…</p>}
      {draft && (
        <>
          {result
            ? (
              <div className={busy || problem ? "stale" : ""}>
                <Verdict draft={draft} result={result} change={change} waiting={checked !== draft} />
                <div className="columns">
                  <Workspaces result={result} selected={workspace?.name ?? ""} select={open} />
                  <div ref={plan}>
                    {workspace && <PlanView workspace={workspace} version={result.decision.version} />}
                  </div>
                </div>
                <WayBack result={result} />
              </div>
            )
            : !ready(draft) && (
              <section className="panel">
                <h1>Check your own module</h1>
                <ol>
                  <li>Under <b>Published version</b>, press <b>Replace with .tf files</b> and pick the module as it is today.</li>
                  <li>Under <b>Candidate</b>, do the same with the files you want to publish.</li>
                  <li>Press <b>Add workspace</b> for each caller: its .tf file and its state.</li>
                </ol>
              </section>
            )}
          <Files draft={draft} change={change} selected={workspace?.name ?? selected} select={setSelected} />
        </>
      )}
      <footer>
        Invented module, teams and workspaces. The check follows Terraform 1.17 and reads state files only: it never
        contacts a cloud account and keeps nothing you paste.
      </footer>
    </main>
  );
}
