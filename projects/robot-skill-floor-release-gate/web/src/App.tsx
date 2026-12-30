import { useEffect, useRef, useState } from "react";
import { call } from "./api";
import { points, START, targetY, TOUR, type Choice, type ConditionId, type Result, type Site, type Trial } from "./view";

export function App() {
  const [site, setSite] = useState<Site | null>(null);
  const [choice, setChoice] = useState<Choice>(START);
  const [result, setResult] = useState<Result | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [step, setStep] = useState<number | null>(null);
  const [copied, setCopied] = useState("");
  const [own, setOwn] = useState({ mass: 11, friction: 10, extra_delay: 0 });
  const [trial, setTrial] = useState<Trial | null>(null);
  const [trialError, setTrialError] = useState("");
  const latest = useRef(0);

  useEffect(() => { call<Site>("/api/site").then(setSite).catch((e) => setError(e.message)); }, []);
  useEffect(() => {
    const id = ++latest.current;
    setBusy(true);
    setTrial(null);
    setCopied("");
    call<Result>("/api/evaluate", choice)
      .then((r) => { if (id === latest.current) { setResult(r); setError(""); setBusy(false); } })
      .catch((e) => { if (id === latest.current) { setError(e.message); setBusy(false); } });
  }, [choice]);
  useEffect(() => {
    if (step !== null && !busy) document.getElementById(TOUR[step].at)?.scrollIntoView({ block: "start", behavior: "smooth" });
  }, [step, busy]);

  const go = (n: number) => { setStep(n); setChoice(TOUR[n].choice); };
  const change = (part: Partial<Choice>) => setChoice((c) => ({ ...c, ...part }));
  const collect = (id: ConditionId) => setChoice((c) => ({ ...c, collected: [...c.collected, id] }));
  const run = () => { setTrialError(""); call<Trial>("/api/trial", { ...choice, ...own }).then(setTrial).catch((e) => { setTrial(null); setTrialError(e.message); }); };
  const copy = () => navigator.clipboard.writeText(result!.note).then(() => setCopied("Copied"), () => setCopied("Copy failed: select the text"));
  const mark = (id: string) => (step !== null && TOUR[step].at === id ? "card lit" : "card");

  return (
    <main className={step !== null ? "touring" : ""}>
      <header>
        <h1>Is this robot skill ready for the floor?</h1>
        <p>A humanoid arm learns to set a tote down in simulation. Test it under floor conditions, choose what to fix, and decide: ship or hold. The robot, trials, rates and costs are invented.</p>
        <button onClick={() => go(0)}>Start the guided tour</button>
      </header>
      {error && <p className="error" role="alert">{error}</p>}
      {!result || !site ? !error && <p>Training and testing the skill…</p> : (
        <div className={busy ? "busy" : ""} aria-busy={busy}>
          <section id="verdict" className={`${mark("verdict")} verdict ${result.ship ? "go" : "stop"}`} aria-live="polite">
            <h2>{busy ? "Training again…" : result.ship ? "Ship: ready for the floor" : "Hold: not ready"}</h2>
            <ul className="tiles">
              <li><b>{result.sim_rate}%</b><span>placed in simulation</span></li>
              <li className={result.ship ? "" : "bad"}><b>{result.floor_rate}%</b><span>placed in floor trials</span></li>
              <li className={result.compute.latency_ok ? "" : "bad"}><b>{result.compute.latency_ms} ms</b><span>on-robot delay, budget {site.latency_budget_ms}</span></li>
              <li><b>${result.spend.dollars.toLocaleString("en-US")}</b><span>data and training spent</span></li>
            </ul>
            {result.reasons.length > 0 && <ul className="reasons">{result.reasons.map((r) => <li key={r}>{r}</li>)}</ul>}
          </section>

          <section id="setup" className={mark("setup")}>
            <h2>How the skill is built</h2>
            <label>Training
              <select value={choice.training} onChange={(e) => change({ training: e.target.value as Choice["training"] })}>
                <option value="nominal">One tidy simulated setting</option>
                <option value="randomized">Varied weight, drag and delay</option>
              </select>
            </label>
            <label>Model on the robot
              <select value={choice.model} onChange={(e) => change({ model: e.target.value as Choice["model"] })}>
                <option value="full">Full model, 38 W</option>
                <option value="compressed">Compressed (8-bit), 17 W</option>
              </select>
            </label>
            <label>Release bar, per condition
              <select value={choice.bar} onChange={(e) => change({ bar: Number(e.target.value) })}>
                {[80, 85, 90].map((b) => <option key={b} value={b}>{b}% proven</option>)}
              </select>
            </label>
            {result.compute.throttled && <p className="small">{result.compute.watts} W is over the {site.power_budget_w} W the robot can cool, so the chip slows down.</p>}
          </section>

          <section id="floor" className={mark("floor")}>
            <h2>Floor trials</h2>
            <p className="small">“Proven” is the rate that 60 trials support with 95% confidence. It is lower than the rate seen.</p>
            <ul className="rows">
              {result.rows.map((r) => (
                <li key={r.id} className={r.passed ? "pass" : "fail"}>
                  <div><b>{r.name}</b> <span className="small">{r.note}</span></div>
                  <div className="bar"><i style={{ width: `${r.rate}%` }} /><em style={{ left: `${choice.bar}%` }} /></div>
                  <div className="facts">
                    <span>{r.passed ? "✓" : "✗"} {r.ok}/{r.trials} placed, {r.low}% proven{r.too_fast ? `, ${r.too_fast} too fast` : ""}</span>
                    {r.collected ? <span className="small">data collected</span>
                      : !r.passed && <button className="second" disabled={busy} onClick={() => collect(r.id)}>Collect data{r.id === result.weakest ? " (weakest)" : ""}</button>}
                  </div>
                </li>
              ))}
            </ul>
            {choice.collected.length > 0 && <p><button className="second" onClick={() => change({ collected: [] })}>Drop the collected data</button></p>}
          </section>

          <section id="own" className="card">
            <h2>Try one tote of your own</h2>
            {([["mass", "Tote weight, kg", 1, 20], ["friction", "Joint drag, N", 0, 30], ["extra_delay", "Extra delay, ms", 0, 120]] as const).map(([key, label, min, max]) => (
              <label key={key}>{label}: <b>{own[key]}</b>
                <input type="range" min={min} max={max} value={own[key]} onChange={(e) => { setOwn({ ...own, [key]: Number(e.target.value) }); setTrial(null); }} />
              </label>
            ))}
            <button onClick={run} disabled={busy}>Run this tote</button>
            {trialError && <p className="error" role="alert">{trialError}</p>}
            {trial && (
              <div aria-live="polite">
                <p><b>{trial.placed && !trial.too_fast ? `Placed in ${trial.seconds} s.` : trial.too_fast ? "Stopped: the arm moved too fast." : "Not placed."}</b> Top speed {trial.peak_speed} m/s, limit {trial.speed_limit}.</p>
                <svg viewBox="0 0 300 120" role="img" aria-label="Arm position over three seconds; the dashed line is the target">
                  <line x1="0" x2="300" y1={targetY(trial.path, trial.target)} y2={targetY(trial.path, trial.target)} className="target" />
                  <polyline points={points(trial.path, trial.target)} />
                </svg>
              </div>
            )}
          </section>

          <section className="card">
            <h2>Release note</h2>
            <pre>{result.note}</pre>
            <button className="second" onClick={copy}>Copy note</button> <span role="status">{copied}</span>
          </section>
        </div>
      )}
      {step !== null && (
        <aside className="tour" role="dialog" aria-label="Guided tour">
          <b>{step + 1}/{TOUR.length} {TOUR[step].title}</b>
          <p>{TOUR[step].text}</p>
          <div>
            <button className="second" onClick={() => setStep(null)}>Close</button>
            <button className="second" disabled={step === 0} onClick={() => go(step - 1)}>Back</button>
            <button disabled={busy} onClick={() => (step === TOUR.length - 1 ? setStep(null) : go(step + 1))}>{step === TOUR.length - 1 ? "Finish" : "Next"}</button>
          </div>
        </aside>
      )}
    </main>
  );
}
