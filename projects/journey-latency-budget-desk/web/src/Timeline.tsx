import { useState } from "react";
import type { Analysis, Drawing } from "./types";
import { axisEnd, bars, seconds } from "./view";

function Lane({ title, d, axis, promise }: { title: string; d: Drawing; axis: number; promise: number }) {
  const late = d.end > promise;
  return (
    <div className="lane">
      <h3>
        {title}: {seconds(d.end)}{" "}
        <span className={late || d.failed ? "bad" : "good"}>{d.failed ? "✕ ends with a person" : late ? "✕ late" : "✓ on time"}</span>
      </h3>
      <div className="gantt">
          {d.rows.map((row, i) => {
            const b = bars(row, axis);
            const state = row.cut ? "cut off" : row.failed ? "failed" : "";
            const tip = `${row.step} (${row.team}): ${seconds(row.end - row.start)}${state && `, ${state}`}`;
            return (
              <div className="g-row" key={i} title={tip}>
                <span className="g-name" style={{ paddingLeft: Math.min(row.depth, 6) * 12 }}>
                  {row.step.slice(row.step.indexOf("/") + 1)}
                  {row.attempt ? ` (try ${row.attempt + 1})` : ""}
                </span>
                <span className="g-track">
                  <i className="g-promise" style={{ left: `${(100 * promise) / axis}%` }} />
                  <i className="g-whole" style={{ left: `${b.whole.left}%`, width: `${b.whole.width}%` }} />
                  {b.waited.map((w, k) => (
                    <i key={k} className={row.failed && row.depth ? "g-wait lost" : "g-wait"} style={{ left: `${w.left}%`, width: `${w.width}%` }} />
                  ))}
                </span>
                <span className="g-time">{seconds(row.end - row.start)}{state && <b> {state}</b>}</span>
              </div>
            );
          })}
      </div>
      {d.hidden > 0 && <p className="quiet">{d.hidden} more calls are not drawn.</p>}
    </div>
  );
}

export function Timeline({ a }: { a: Analysis }) {
  const names = Object.keys(a.examples);
  const [picked, setPicked] = useState("");
  const [which, setWhich] = useState("95th percentile");
  const name = names.includes(picked) ? picked : names[0];
  const pair = a.examples[name]?.[which];
  if (!pair) return null;
  const promise = a.today.find((j) => j.name === name)!.promise_ms;
  const axis = axisEnd(pair.before.end, pair.after.end, promise);
  return (
    <section>
      <h2>One request, call by call</h2>
      <p>Where one recorded request spent its time, and what changes with the plan.</p>
      <div className="controls">
        <label>Journey{" "}
          <select value={name} onChange={(e) => setPicked(e.target.value)}>{names.map((n) => <option key={n}>{n}</option>)}</select>
        </label>
        <label>Request{" "}
          <select value={which} onChange={(e) => setWhich(e.target.value)}>
            {Object.keys(a.examples[name]).map((k) => <option key={k}>{k}</option>)}
          </select>
        </label>
      </div>
      <p className="legend">
        <span><i className="g-wait" /> the customer waits for this</span>
        <span><i className="g-wait lost" /> waited for a call that failed</span>
        <span><i className="g-whole" /> running, nobody waits</span>
        <span><i className="g-promise" /> promise, {seconds(promise)}</span>
      </p>
      <Lane title="As recorded" d={pair.before} axis={axis} promise={promise} />
      {a.changes.length > 0 && <Lane title="Same request with the plan" d={pair.after} axis={axis} promise={promise} />}
    </section>
  );
}
