import { active, type Run } from "../lib/run";
import { number, seconds } from "../lib/text";
import { Who } from "./steps";

const PHASES: Record<string, string> = {
  proof: "Sending the proof again",
  search: "Searching",
  random: "Comparison: the same budget in a plain random order",
  everyday: "Checking that the everyday paths still work",
};

export function Queue({ run }: { run: Run }) {
  if (run.state === "waiting") {
    return (
      <p className="queue" role="status">
        Another run is going on. {run.place > 0 ? `Your place in the line: ${run.place}. It starts by itself.` : "Yours is about to start."}
      </p>
    );
  }
  if (run.state === "failed") return <p className="error" role="alert">{run.why}</p>;
  return null;
}

export function Live({ run, name }: { run: Run; name: (call: string) => string }) {
  const p = run.progress;
  if (!active(run) || run.state === "waiting") return <Queue run={run} />;
  return (
    <div className="live">
      <p role="status"><span className="pulse" aria-hidden /> {PHASES[run.phase] ?? "Starting a copy of the service"}</p>
      {p && (
        <>
          <dl className="numbers">
            <div><dt>sequences tried</dt><dd>{number(p.sequences)}</dd></div>
            <div><dt>calls sent</dt><dd>{number(p.calls)}</dd></div>
            <div><dt>calls per second</dt><dd>{run.phase === "search" ? number(p.per_second) : "-"}</dd></div>
            <div><dt>search time</dt><dd>{seconds(p.ms)}</dd></div>
          </dl>
          {run.phase === "search" && p.now && (
            <ol className="now" aria-label="The current sequence">
              {p.now.map((s, i) => (
                <li key={i}>
                  <Who name={s.who} />
                  <span>{name(s.call)}</span>
                  <b>{s.status}</b>
                </li>
              ))}
            </ol>
          )}
        </>
      )}
    </div>
  );
}
