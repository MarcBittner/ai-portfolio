import { useEffect, useState } from "react";
import type { Run } from "./types";
import { plain, wanted } from "./view";

const PACE = 1100;

export function GoalLine({ run }: { run: Run }) {
  return (
    <p className={`goal ${run.outcome === "reached" ? "good" : "bad"}`}>
      Goal: wanted <code>{wanted(run)}</code>, got <code>{plain(run.got)}</code>
      {run.changed_outside.length > 0 && <>. Also changed: <code>{run.changed_outside.map(plain).join(", ")}</code></>}
    </p>
  );
}

/** Draws the frames the replay returned. It decides nothing itself. */
export function Phone({ run, name }: { run: Run; name: string }) {
  const [at, setAt] = useState(0);
  const last = run.frames.length - 1;
  useEffect(() => setAt(0), [run]);
  useEffect(() => {
    if (at >= last) return;
    const t = setTimeout(() => setAt(at + 1), PACE);
    return () => clearTimeout(t);
  }, [at, last, run]);
  const f = run.frames[Math.min(at, last)];
  if (!f) return null;
  const done = at >= last;
  const stopped = run.outcome === "stopped";
  return (
    <figure className="phonewrap" aria-label={`Phone carrying out ${name}`}>
      <div className="phone">
        <div className="speaker" />
        <div className="bar">{f.title}</div>
        <ul className="screen" key={`${f.screen}-${at}`}>
          {f.controls.map((c, i) => (
            <li key={i} className={`c-${c.kind}${i === f.tapped ? " tapped" : ""}`}>
              <span>{c.label}</span>
              {c.kind === "switch" && <span className={`switch ${c.value === "on" ? "on" : ""}`}>{c.value}</span>}
              {c.kind === "row" && <span aria-hidden="true">›</span>}
              {i === f.tapped && <b className="finger">step {f.step}</b>}
            </li>
          ))}
        </ul>
        {f.notice && <div className="notice" role="status">{f.notice}</div>}
      </div>
      <figcaption>
        <p className="muted">{done ? (stopped ? `Stopped at step ${f.step}` : "After the last step")
          : `Step ${f.step} of ${run.frames.at(-1)?.step ?? run.frames.at(-2)?.step}`}</p>
        <button className="quiet" onClick={() => setAt(Math.max(0, Math.min(at, last) - 1))} disabled={at === 0}>Back</button>{" "}
        <button className="quiet" onClick={() => setAt(at + 1)} disabled={done}>Next</button>{" "}
        <button className="quiet" onClick={() => setAt(0)} disabled={at === 0}>Play again</button>
      </figcaption>
    </figure>
  );
}
