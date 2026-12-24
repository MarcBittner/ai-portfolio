import { useEffect, useRef, useState } from "react";
import { api } from "./api";
import { longestHold, lookups, nf, readJournal } from "./logic";
import type { LiveState, Run, SetAside } from "./types";

const TITLE: Record<Run["phase"], string> = {
  running: "Rolling out",
  interrupted: "Stopped halfway",
  check_failed: "The check stopped the swap",
  failed: "ClickHouse refused a step",
  done: "The new model is live",
  abandoned: "Abandoned: the live table is as it was",
};

interface Props {
  run: Run;
  state: LiveState;
  busy: boolean;
  onResume: () => void;
  onAbandon: () => void;
}

function Aside() {
  const [data, setData] = useState<SetAside | null>(null);
  const [error, setError] = useState("");
  const load = () => api.setAside().then((r) => setData(r.set_aside), (e: Error) => setError(e.message));
  if (error) return <p className="error">{error}</p>;
  if (!data) return <button onClick={load}>Show rows set aside</button>;
  return (
    <>
      <p>
        The newest rows in <code>{data.table}</code>, as they came in:
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {data.columns.map((c) => (
                <th key={c}>{c}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.rows.map((r, i) => (
              <tr key={i}>
                {r.map((v, j) => (
                  <td key={j}>{v === "" ? <i>empty</i> : String(v)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

function Result({ run, state }: { run: Run; state: LiveState }) {
  const { missing, doubled } = state.totals;
  const found = lookups(run);
  return (
    <ul className="result">
      <li>
        {nf.format(state.totals.stored)} events stored = {nf.format(state.totals.in_table)} in the table + {nf.format(state.totals.set_aside)} set aside.{" "}
        <b>
          {nf.format(missing)} missing, {nf.format(doubled)} doubled.
        </b>
      </li>
      {state.rollup && state.totals.rollup !== null && (
        <li>
          The rollup {state.rollup.name} counts {nf.format(state.totals.rollup)} events,{" "}
          {state.totals.rollup === state.totals.stored ? "as many as were stored." : `but ${nf.format(state.totals.stored)} were stored.`}
        </li>
      )}
      <li>The rollout held writes back for {nf.format(longestHold(run))} ms at the longest.</li>
      {found && (
        <li>
          Finding one {found.after.column} reads {nf.format(found.after.read)} rows. Before, it read {nf.format(found.before.read)}.
        </li>
      )}
    </ul>
  );
}

export function RunView({ run, state, busy, onResume, onAbandon }: Props) {
  const { steps, parts } = readJournal(run);
  const top = useRef<HTMLElement>(null);
  // On a phone the button that starts a rollout sits below the place where its steps appear.
  useEffect(() => {
    if (top.current && top.current.getBoundingClientRect().top < 0) top.current.scrollIntoView();
  }, [run.phase]);
  const stopped = run.phase === "interrupted" || run.phase === "check_failed" || run.phase === "failed";
  return (
    <section ref={top} className={`run ${run.phase}`} aria-live="polite">
      <h2>{TITLE[run.phase]}</h2>
      {run.reason && <p className="reason">{run.reason}</p>}
      {stopped && (
        <div className="buttons">
          <button className="main" disabled={busy || !state.database.up} onClick={onResume}>
            {run.phase === "interrupted" ? "Resume from the journal" : "Copy again from the live table"}
          </button>
          <button disabled={busy || !state.database.up} onClick={onAbandon}>
            Abandon
          </button>
        </div>
      )}
      {run.phase === "done" && <Result run={run} state={state} />}
      <ol className="progress">
        {steps.map((s) => (
          <li key={s.key} className={s.state}>
            <b>{s.title}</b> <span>{s.note}</span>
            {s.key === "copy" && parts.length > 0 && (
              <div className="parts">
                {parts.map((p) => (
                  <span key={p.id} className={p.state} title={`${nf.format(p.rows)} rows`}>
                    {p.id}
                    {p.retried && <em>copied again</em>}
                  </span>
                ))}
              </div>
            )}
          </li>
        ))}
      </ol>
      {run.phase === "done" && state.totals.set_aside > 0 && <Aside />}
      <details>
        <summary>Journal, {run.journal.length} entries</summary>
        <div className="scroll">
          <table className="journal">
            <tbody>
              {run.journal.map((e, i) => (
                <tr key={i}>
                  <td>{(e.ms / 1000).toFixed(2)} s</td>
                  <td>
                    <code>{e.step}</code>
                  </td>
                  <td>{e.state}</td>
                  <td>{e.note}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </section>
  );
}
