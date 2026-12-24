import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError } from "./api";
import { Editor } from "./Editor";
import { balance, changedLines, nf, PRESETS } from "./logic";
import { PlanView } from "./PlanView";
import { RunView } from "./RunView";
import type { Decisions, Fault, LiveState, Plan } from "./types";

const FAULTS: [Fault, string][] = [
  ["none", "no, let it run"],
  ["kill_database", "kill ClickHouse during the copy"],
  ["kill_worker", "kill the rollout worker during the copy"],
  ["lose_row", "lose one row of the copy"],
];

function Strip({ state }: { state: LiveState }) {
  const { missing, doubled } = balance(state.totals);
  const cells: [string, string, string][] = [
    ["Rows in the table", nf.format(state.totals.in_table), ""],
    ["Events sent", nf.format(state.sent), state.feed_full ? "feed full, reset to go on" : ""],
    ["Waiting in the buffer", nf.format(state.waiting), state.writes_held ? "writes held" : state.feed_error ? "retrying" : ""],
    ["Set aside", nf.format(state.totals.set_aside), ""],
    ["Missing", nf.format(missing), ""],
    ["Doubled", nf.format(doubled), ""],
  ];
  return (
    <dl className="strip">
      {cells.map(([label, value, note]) => (
        <div key={label}>
          <dt>{label}</dt>
          <dd>
            {value} {note && <small>{note}</small>}
          </dd>
        </div>
      ))}
    </dl>
  );
}

export function App() {
  const [state, setState] = useState<LiveState | null>(null);
  const [text, setText] = useState<string | null>(null);
  const [decisions, setDecisions] = useState<Decisions>({});
  const [plan, setPlan] = useState<Plan | null>(null);
  const [checking, setChecking] = useState(false);
  const [modelError, setModelError] = useState<{ message: string; line?: number } | null>(null);
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);
  const [fault, setFault] = useState<Fault>("none");
  const asked = useRef(0);

  const refresh = useCallback(async () => {
    try {
      const s = await api.state();
      setState(s);
      setText((t) => t ?? (s.version === 1 && !s.run ? PRESETS[0]!.apply(s.source) : s.source));
      return s;
    } catch (e) {
      setProblem((e as Error).message);
    }
  }, []);

  const phase = state?.run?.phase;
  const running = phase === "running";
  const open = phase !== undefined && phase !== "done" && phase !== "abandoned";

  useEffect(() => {
    let timer = 0;
    let stopped = false;
    const tick = async () => {
      if (!document.hidden) await refresh();
      if (!stopped) timer = window.setTimeout(tick, running ? 300 : 1000);
    };
    void tick();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [refresh, running]);

  const version = state?.version;
  useEffect(() => {
    if (text === null || version === undefined || open) return;
    const mine = ++asked.current;
    setChecking(true);
    const timer = window.setTimeout(async () => {
      try {
        const { plan } = await api.plan(text, decisions);
        if (mine !== asked.current) return;
        setPlan(plan);
        setModelError(null);
      } catch (e) {
        if (mine !== asked.current) return;
        setPlan(null);
        setModelError({ message: (e as Error).message, line: e instanceof ApiError ? e.line : undefined });
      }
      setChecking(false);
    }, 400);
    return () => clearTimeout(timer);
  }, [text, decisions, version, open]);

  const act = async (work: () => Promise<unknown>, after?: (s: LiveState) => void) => {
    setBusy(true);
    setProblem("");
    try {
      await work();
    } catch (e) {
      setProblem((e as Error).message);
      setBusy(false);
      return;
    }
    const s = await refresh();
    if (s) after?.(s);
    setBusy(false);
  };

  const propose = (source: string) => {
    setDecisions({});
    setText(source);
  };

  if (!state || text === null) {
    return (
      <main>
        <h1>Live model change rollout</h1>
        <p>{problem || "Starting ClickHouse and filling a table for you..."}</p>
      </main>
    );
  }

  const same = text === state.source;
  return (
    <main>
      <header>
        <div>
          <h1>Will this model change lose rows?</h1>
          <p>
            <code>{state.table}</code> is a live ClickHouse table, version {state.version}. Events keep coming in while you change its TypeScript model.
          </p>
        </div>
        <div className="buttons">
          <span className={state.database.up ? "db up" : "db down"}>
            {state.database.up ? "ClickHouse is up" : "ClickHouse is restarting"}
            {state.database.restarts > 0 && `, ${state.database.restarts} restart${state.database.restarts === 1 ? "" : "s"}`}
          </span>
          <button disabled={busy} onClick={() => act(api.reset, (s) => { propose(PRESETS[0]!.apply(s.source)); setFault("none"); })}>
            Reset sample data
          </button>
        </div>
      </header>
      <Strip state={state} />
      {problem && <p className="error" role="alert">{problem}</p>}

      <div className="columns">
        <section className="model">
          <h2>Proposed model</h2>
          <div className="presets" role="group" aria-label="Try a change">
            {PRESETS.map((p) => {
              const next = p.apply(state.source);
              return (
                <button key={p.label} className={text === next && !same ? "on" : ""} disabled={open || next === state.source} onClick={() => propose(next)}>
                  {p.label}
                </button>
              );
            })}
          </div>
          <Editor value={text} changed={changedLines(state.source, text)} error={modelError} locked={open} onChange={setText} />
          {modelError && (
            <p className="error" role="alert">
              {modelError.line ? `Line ${modelError.line}: ` : ""}
              {modelError.message}
            </p>
          )}
          <p className="hint">Marked lines differ from the live model. Edit anything, or paste a model of your own. <b>Make this the live table</b> starts over with a table of that shape, filled with invented rows.</p>
          <div className="buttons">
            <button disabled={open || same} onClick={() => propose(state.source)}>
              Back to the live model
            </button>
            <button disabled={open || busy || same || !!modelError} onClick={() => act(() => api.deploy(text), (s) => propose(s.source))}>
              Make this the live table
            </button>
          </div>
        </section>

        <div className="outcome">
          {state.run && (open || same) && (
            <RunView
              key={state.run.id}
              run={state.run}
              state={state}
              busy={busy}
              onResume={() => act(api.resume)}
              onAbandon={() => act(api.abandon)}
            />
          )}
          {!open && !(state.run && same) && (
            <section className={`plan ${plan?.status ?? ""} ${checking ? "checking" : ""}`}>
              <h2>{plan ? plan.headline : modelError ? "This model cannot be read" : "Reading the live table..."}</h2>
              {phase === "abandoned" && <p>The last rollout was abandoned. The live table is as it was.</p>}
              {plan && plan.route !== "nothing" && plan.status !== "blocked" && (
                <div className="launch">
                  <button
                    className="main"
                    disabled={busy || checking || plan.status !== "ready"}
                    onClick={() => act(() => api.rollout(text, decisions, plan.route === "rebuild" ? fault : "none"), (s) => setText(s.run?.phase === "done" ? s.source : text))}
                  >
                    Roll out
                  </button>
                  {plan.route === "rebuild" && (
                    <label>
                      Break it on purpose:{" "}
                      <select value={fault} onChange={(ev) => setFault(ev.target.value as Fault)}>
                        {FAULTS.map(([v, l]) => (
                          <option key={v} value={v}>
                            {l}
                          </option>
                        ))}
                      </select>
                    </label>
                  )}
                </div>
              )}
              {plan && <PlanView plan={plan} decisions={decisions} onChoose={(id, value) => setDecisions((d) => ({ ...d, [id]: value }))} />}
            </section>
          )}
        </div>
      </div>
    </main>
  );
}
