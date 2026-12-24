import { useEffect, useState, type CSSProperties } from "react";
import type { Failure, Report, Run } from "./types";
import { dayOnly, missingFields, place, span, statusText, ticks, when } from "./view";

export function Runs({ report }: { report: Report }) {
  const [chosen, setChosen] = useState<string | null>(null);
  const view = span(report.runs, report.window);
  const window = Date.parse(report.window);
  const machines = [...new Set(report.runs.map((r) => r.machine))];
  const known = report.runs.some((r) => r.id === chosen);
  useEffect(() => { if (!known) setChosen(null); }, [known]);

  return (
    <section className="runs" style={{ "--window": `${place(window, view)}%` } as CSSProperties}>
      <h2>Open agent runs</h2>
      <p className="hint">
        Each bar runs from the start of a run to its time limit. A bar that crosses the line can still be open when you apply. Press a run to see its next steps. “Can fail” means that it depends on the answer.
      </p>
      {report.runs.length === 0 && <p>No run is open.</p>}
      {report.runs.length > 0 && (
        <div className="axis row" aria-hidden="true">
          <span className="track">
            {ticks(view).filter((at) => Math.abs(place(at, view) - place(window, view)) > 11).map((at) => <i key={at} style={{ left: `${place(at, view)}%` }}>{dayOnly(at)}</i>)}
            <em>Apply</em>
          </span>
        </div>
      )}
      {machines.map((machine) => {
        const mine = report.runs.filter((r) => r.machine === machine);
        const failing = mine.filter((r) => r.status === "fails").length;
        return (
          <div key={machine} className="lane">
            <h3>{machine} <small>{failing ? `${failing} of ${mine.length} fail` : `${mine.length} open, none fails`}</small></h3>
            {mine.map((run) => (
              <div key={run.id}>
                <button className={`row ${run.status}`} aria-expanded={run.id === chosen}
                  onClick={() => setChosen(run.id === chosen ? null : run.id)}>
                  <span className="name">{run.name}</span>
                  <span className="track"><Bar run={run} view={view} window={window} /></span>
                  <span className="status">{statusText(run)}</span>
                </button>
                {run.id === chosen && <Detail run={run} />}
              </div>
            ))}
          </div>
        );
      })}
    </section>
  );
}

function Bar({ run, view, window }: { run: Run; view: { from: number; to: number }; window: number }) {
  const from = place(Date.parse(run.started), view);
  const to = run.ends ? place(Date.parse(run.ends), view) : 100;
  const middle = Math.min(to, Math.max(from, place(window, view)));
  return (
    <>
      <b className="past" style={{ left: `${from}%`, width: `${middle - from}%` }} />
      <b className="rest" style={{ left: `${middle}%`, width: `${to - middle}%` }} />
    </>
  );
}

function Detail({ run }: { run: Run }) {
  return (
    <div className="detail">
      <p>
        Started {when(run.started)}, now at <code>{run.state || "an unknown state"}</code>.{" "}
        {run.ends ? `Its time limit is ${when(run.ends)}.` : "It has no time limit."}{" "}
        {run.older && <strong>It runs on an older workflow definition than the live one.</strong>}
      </p>
      {run.failures.length === 0 && <p>{run.why[0]?.toUpperCase()}{run.why.slice(1)}.</p>}
      {run.failures.map((failure) => <Trace key={failure.finding + failure.state} failure={failure} />)}
      {run.calls.length > 0 && (
        <div className="scroll">
          <table>
            <thead><tr><th>Step still to come</th><th>Calls</th><th>Code today</th><th>Code after the apply</th></tr></thead>
            <tbody>
              {run.calls.map((call) => (
                <tr key={call.state + call.function} className={call.code === call.was ? "" : "moved"}>
                  <td>{call.state}</td><td><code>{call.function}</code></td><td>{call.was}</td>
                  <td>{call.code === "?" ? "none" : call.code}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function Trace({ failure }: { failure: Failure }) {
  const missing = missingFields(failure.needs, failure.sent);
  return (
    <div className="trace">
      <ol>
        {failure.route.map((state, i) => (
          <li key={i} className={i === failure.route.length - 1 ? "stop" : ""}>{state}</li>
        ))}
      </ol>
      <p>{failure.message[0].toUpperCase()}{failure.message.slice(1)}.{failure.caughtBy && ` The run goes on to its error route, ${failure.caughtBy}.`}</p>
      {failure.kind === "payload" && (
        <div className="pair">
          <div><h4>This run will send</h4><pre>{JSON.stringify(failure.sent, null, 1)}</pre></div>
          <div>
            <h4>The new code accepts{missing.length > 0 && <>, missing: <mark>{missing.join(", ")}</mark></>}</h4>
            <pre>{JSON.stringify(failure.needs, null, 1)}</pre>
          </div>
        </div>
      )}
      {failure.kind === "denied" && <pre>{String(failure.needs)} on {String(failure.sent)}</pre>}
    </div>
  );
}
