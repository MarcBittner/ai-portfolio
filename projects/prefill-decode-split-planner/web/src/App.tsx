import { useEffect, useMemo, useRef, useState } from "react";
import { Drills } from "./Drills";
import { Inputs } from "./Inputs";
import { GainMap } from "./GainMap";
import { Pool } from "./pool";
import { prepare, SAMPLE, type Setup } from "./setup";
import { Why } from "./Why";
import { headline, layoutName, rateText, spread } from "./words";
import type { Full } from "./worker";

const KEY = "prefill-decode-split-planner";

function load(): Setup {
  try {
    const old = JSON.parse(localStorage.getItem(KEY) ?? "");
    if (old?.workload && Object.keys(SAMPLE).every((k) => typeof old[k] === typeof SAMPLE[k as keyof Setup])) return old;
  } catch { /* first visit, or unreadable */ }
  return SAMPLE;
}

export function App() {
  const [setup, setSetup] = useState(load);
  const [full, setFull] = useState<{ of: Setup; got: Full } | null>(null);
  const [failed, setFailed] = useState("");
  const pool = useRef(new Pool(1));

  const { ready, problem } = useMemo(() => {
    try {
      return { ready: prepare(setup), problem: "" };
    } catch (err) {
      return { ready: null, problem: err instanceof Error ? err.message : String(err) };
    }
  }, [setup]);

  useEffect(() => {
    try { localStorage.setItem(KEY, JSON.stringify(setup)); } catch { /* private window */ }
    if (!ready) return;
    let stale = false;
    setFailed("");
    const timer = setTimeout(() => {
      pool.current.clear();
      pool.current.run({ kind: "answer", fleet: ready.fleet, traces: ready.traces, margin: setup.margin })
        .then((got) => { if (!stale) setFull({ of: setup, got }); })
        .catch((err: Error) => { if (!stale) setFailed(err.message); });
    }, 250);
    return () => { stale = true; clearTimeout(timer); pool.current.clear(); };
  }, [setup, ready]);

  const fresh = full && full.of === setup && ready ? full.got : null;
  const cost = (rate: number) => {
    if (!rate || !ready) return null;
    const dollars = (setup.servers * setup.gpus * setup.gpuHour) / ((rate * ready.meanTokens * 3600) / 1e6);
    return dollars >= 0.995 ? `$${dollars.toFixed(2)}` : `$${dollars.toFixed(3)}`;
  };

  return (
    <>
      <header>
        <div>
          <h1>Split prefill and decode, or keep them together?</h1>
          <p>For teams that run LLM inference on their own GPUs. On shared servers, long prompts hold up running answers.
            On separate servers they do not, but each KV cache must cross the network. This planner says which layout
            gives more goodput within your TTFT and TPOT limits, and why.</p>
          <p><b>Pick a workload or change a number. The answer follows.</b> <a className="jump" href="#case">Change the case</a></p>
        </div>
        <button className="plain" onClick={() => setSetup(SAMPLE)}>Reset sample data</button>
      </header>
      <main>
        <Inputs setup={setup} onChange={setSetup} ready={ready} />
        <div className="results">
          <section className={`answer ${fresh?.verdict.choice ?? ""}`} aria-live="polite">
            {problem ? <p className="problem" role="alert">{problem}</p>
              : failed ? <p className="problem" role="alert">{failed}</p>
              : !fresh ? <p className="line quiet">Simulating both layouts… This takes a few seconds, with long answers up to a minute and a half.</p>
              : <>
                <p className="line">{headline(fresh.verdict)}</p>
                <p>{spread(fresh.verdict, setup.margin)}</p>
                <Bars full={fresh} cost={cost} />
              </>}
          </section>
          {fresh && ready && fresh.verdict.choice !== "neither" && <Why full={fresh} ready={ready} />}
          {ready && <GainMap setup={setup} ready={ready} onPick={setSetup} />}
          {fresh && ready && fresh.verdict.choice !== "neither" && <Drills key={JSON.stringify(setup)} full={fresh} ready={ready} />}
        </div>
      </main>
      <footer className="quiet">Traffic and prices are invented. Model shapes are the published ones, GPU figures are the
        makers’ peak numbers. Times come from a formula and a request-by-request simulation in your browser, not from GPUs.</footer>
    </>
  );
}

function Bars({ full, cost }: { full: Full; cost: (rate: number) => string | null }) {
  const { together, split } = full.verdict.best;
  const most = Math.max(together.rate, split.rate) || 1;
  return (
    <div className="bars" role="table" aria-label="Requests a second on time">
      {([["Together", "together", together], ["Split", "split", split]] as const).map(([name, kind, c]) => (
        <div className="bar" role="row" key={kind}>
          <div role="cell"><b>{name}</b> <span className="quiet">{c.rate ? layoutName(c.layout) : "meets the limits at no rate"}</span></div>
          <div role="cell" className="track"><i className={kind} style={{ width: `${(100 * c.rate) / most}%` }} /></div>
          <div role="cell"><b>{rateText(c.rate)}</b> requests/s on time{cost(c.rate) && <>, {cost(c.rate)} per million tokens</>}</div>
        </div>
      ))}
      <p className="quiet">This is goodput: the highest rate of the whole fleet at which at least 90% of the requests meet both limits. Each layout gets its best step size or server mix. Tokens count prompt and answer.</p>
    </div>
  );
}
