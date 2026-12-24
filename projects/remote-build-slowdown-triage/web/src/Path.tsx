import type { Result } from "./types";
import { span } from "./view";

export default function Path({ r }: { r: Result }) {
  const whole = r.replayAll || 1;
  const names = new Map(r.factors.map((f) => [f.id, f.name]));
  const bar = (start: number, len: number) => ({ left: `${(100 * start) / whole}%`, width: `${(100 * len) / whole}%` });
  return (
    <section>
      <h2>The chain that set the finish time</h2>
      <p className="hint">
        {r.path.length} actions, one after another, {span(whole)} in the replay. Pale is waiting for an executor, grey is moving files, solid is running. The colour is the main cause.
      </p>
      <div className="scroll tall">
        <ol className="path">
          {r.path.map((s, i) => (
            <li key={i} title={`${s.action}: queued ${span(s.queue)}, files ${span(s.transfer)}, ran ${span(s.work)}`}>
              <span className="name"><code>{s.action}</code></span>
              <span className="track">
                <i className={`wait f-${s.factor || "none"}`} style={bar(s.start, s.queue)} />
                <i className="move" style={bar(s.start + s.queue, s.transfer)} />
                <i className={`f-${s.factor || "none"}`} style={bar(s.start + s.queue + s.transfer, s.work)} />
              </span>
              <span className="len">{span(s.queue + s.transfer + s.work)}</span>
              <span className="why">{names.get(s.factor) ?? "as before"}</span>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
