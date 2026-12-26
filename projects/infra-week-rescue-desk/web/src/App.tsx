import { useCallback, useEffect, useRef, useState } from "react";
import { getPlan, getSample } from "./api";
import { Broken, Steps } from "./Broken";
import { Happened } from "./Happened";
import { OwnWeek } from "./OwnWeek";
import { Jobs, WeekGrid } from "./WeekGrid";
import type { Answer, Sample, State } from "./types";
import { FRESH, headline } from "./view";

const KEY = "infra-week";

function stored(): State {
  try {
    const s = JSON.parse(sessionStorage.getItem(KEY) ?? "null");
    return s && Array.isArray(s.events) && Array.isArray(s.steps) ? { ...FRESH, ...s } : FRESH;
  } catch {
    return FRESH;
  }
}

export default function App() {
  const [state, setState] = useState<State>(stored);
  const [sample, setSample] = useState<Sample>();
  const [answer, setAnswer] = useState<Answer>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(true);
  const turn = useRef(0);
  const verdict = useRef<HTMLElement>(null);

  const plan = useCallback(async (s: State) => {
    const mine = ++turn.current;
    setBusy(true);
    try {
      const got = await getPlan(s);
      if (mine === turn.current) { setAnswer(got); setError(""); }
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
    }
    if (mine === turn.current) setBusy(false);
  }, []);

  const first = useCallback(() => getSample().then(setSample, (e) => { setError(e.message); setBusy(false); }), []);
  useEffect(() => { void first(); }, [first]);
  useEffect(() => {
    try { sessionStorage.setItem(KEY, JSON.stringify(state)); } catch { /* private mode: the page works without it */ }
    const wait = setTimeout(() => void plan(state), 120);
    return () => clearTimeout(wait);
  }, [state, plan]);

  // busy at once, not when the request starts: a second quick press must not take a step twice
  const change = (part: Partial<State>) => { setBusy(true); setState((s) => ({ ...s, ...part })); };
  const broken = answer ? answer.dated - answer.kept : 0;

  return (
    <main>
      <header>
        <div>
          <h1>Infra week rescue desk</h1>
          <p>For whoever runs a systems and network team. It is Monday morning and Friday's plan no longer fits.
            See which patch and audit dates break, why, and which single step saves them.</p>
        </div>
        <button className="quiet" onClick={() => change(FRESH)}>Reset sample data</button>
      </header>

      {error && <p className="error" role="alert">{error}{answer && " The plan below is from before your last change."} <button className="link" onClick={() => { if (!sample) void first(); void plan(state); }}>Try again</button></p>}
      {sample && answer && <Happened state={state} sample={sample} answer={answer} change={change} />}

      {!answer && !error && <p className="wait">Working out the week. The first visit can take some seconds.</p>}
      {answer && (
        <div className={busy ? "busy" : ""} aria-busy={busy}>
          <section ref={verdict} className={`verdict ${broken ? "bad" : "good"}`} aria-live="polite">
            <h2>{headline(answer)}</h2>
            <p>
              {broken ? "Dates set by a directive outrank dates promised to the assessors, and those outrank your own. " : "Nothing to ask for. "}
              {answer.proven ? "All ways to share out the work were searched: no other plan loses less." : "This week is large. The search stopped at its time limit, so a better plan may exist."}
            </p>
          </section>
          {(broken > 0 || state.steps.length > 0) && (
            <div className="two">
              <Broken answer={answer} notice={state.notice} setNotice={(notice) => change({ notice })} />
              <Steps answer={answer} taken={state.steps} busy={busy || error !== ""} setTaken={(steps) => change({ steps })} />
            </div>
          )}
          <WeekGrid answer={answer} />
          <Jobs answer={answer} />
        </div>
      )}
      {sample && <OwnWeek sample={sample} tables={state.tables} change={change} show={() => verdict.current?.scrollIntoView({ block: "center" })} />}
      <footer>The sample team and its week are invented. Your own tables stay in this browser tab. The server plans them and does not keep them.</footer>
    </main>
  );
}
