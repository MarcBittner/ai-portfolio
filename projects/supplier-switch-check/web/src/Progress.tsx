import type { Run } from "./api";
import { unread } from "./format";

const seconds = (ms: number) => `${(ms / 1000).toFixed(1)} s`;

export function Progress({ run, stop }: { run: Run; stop: () => void }) {
  const busy = run.state === "running" || run.state === "waiting";
  const m = run.measured;
  const c = run.summary?.counts;
  const eventful = run.events.some((e) => e.what === "stopped");
  return (
    <section id="progress" className={busy ? "panel" : "plain"}>
      {run.state === "waiting" && <p role="status">Three comparisons are running for other visitors. Your place in line: {run.place}.</p>}
      {run.state === "running" && (
        <div className="row">
          <progress max={run.total} value={run.done} aria-label="People done" />
          <strong>{run.done} of {run.total} people done</strong>
          <button className="danger" disabled={run.shared || !run.process} onClick={stop}>Stop the calculator</button>
          <span className="note">This kills the Python process of your run, number {run.process}.{run.own_files ? "" : " The sample run rests a moment after each person so that you have time to press it."}</span>
        </div>
      )}
      {(busy || eventful) && <ol className="events">{run.events.map((e, i) => (
        <li key={i}>{seconds(e.at_ms)}: process {e.process} {e.what}, {e.done} people done</li>
      ))}</ol>}
      {c && run.options.kind === "suppliers" && unread(c, ["current file", "new file"]) && <p className="blank">{unread(c, ["current file", "new file"])} Open a person to see which and why.</p>}
      {run.notes.map((n) => <p key={n} className="note">{n}.</p>)}
      {m && c && (
        <details>
          <summary>Measured here: {m.people_per_second} people per second, one process</summary>
          <ul>
            <li>Time per person: median {m.median_ms} ms, 95th percentile {m.p95_ms} ms. This includes reading both files and saving.</li>
            {m.pause_ms > 0 && <li>The rest of {m.pause_ms} ms after each person is not counted.</li>}
            <li>Stops of the calculator: {m.stops}. Time lost until the next result: {m.lost_to_stops_ms} ms.</li>
          </ul>
          <div className="scroll">
            <table>
              <thead><tr><th>Records</th><th className="n">Used</th><th className="n">Joined</th><th className="n">Dropped</th><th className="n">Not understood</th><th className="n">In the files</th></tr></thead>
              <tbody>{(["left", "right"] as const).slice(0, run.options.kind === "suppliers" ? 2 : 1).map((s) => (
                <tr key={s}><td>{s === "left" ? "Current supplier" : "New supplier"}</td><td className="n">{c[s].used}</td><td className="n">{c[s].joined}</td><td className="n">{c[s].dropped}</td>
                  <td className="n">{c[s].not_understood}</td><td className="n">{c[s].used + c[s].joined + c[s].dropped + c[s].not_understood}</td></tr>
              ))}</tbody>
            </table>
          </div>
        </details>
      )}
    </section>
  );
}
