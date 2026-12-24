import { FindingCard } from "./Findings";
import type { Answer, Change, Space, Step } from "./types";
import { at } from "./view";

export function Timeline({ space, steps }: { space: Space; steps: Step[] }) {
  const { start, minutes } = space.window;
  const span = Math.max(minutes, ...steps.map((s) => s.safe_until));
  const pct = (m: number) => `${(100 * m) / span}%`;
  const of = (id: string) => space.changes.find((c) => c.id === id)!;
  const hours = Array.from({ length: Math.floor(span / 60) + 1 }, (_, i) => i * 60);
  return (
    <div className="scroll">
      <div className="time">
        {space.clusters.map((c) => (
          <div key={c.name} className="lane">
            <span>{c.name}</span>
            <div className="track">
              {steps.filter((s) => of(s.id).cluster === c.name).map((s) => (
                <div key={s.id}>
                  <div className="reserve" style={{ left: pct(s.end), width: pct(s.safe_until - s.end) }} />
                  <div className={`slot ${s.one_way.length ? "way" : ""}`} style={{ left: pct(s.start), width: pct(s.end - s.start) }}
                    title={`${s.id} ${of(s.id).title}, ${at(start, s.start)} to ${at(start, s.end)}`}>{s.id.replace(/^CHG-/, "")}</div>
                </div>
              ))}
            </div>
          </div>
        ))}
        <div className="lane axis"><span /><div className="track">
          {hours.map((h) => <i key={h} style={{ left: pct(h) }}>{at(start, h)}</i>)}
        </div></div>
      </div>
      <p className="key">Solid: running. Dark: a one-way step. Striped: minutes kept free to take the step back or repair it.</p>
    </div>
  );
}

export function Plan({ space, answer, begin }: { space: Space; answer: Answer; begin: () => void }) {
  const of = (id: string): Change => space.changes.find((c) => c.id === id)!;
  const { go, hold } = answer.plan;
  const { start } = space.window;
  return (
    <>
      <div className="planhead">
        <h2>{go.length} go, {hold.length} wait</h2>
        <button className="main" disabled={!go.length} onClick={begin}>Start the window</button>
      </div>
      {go.length > 0 && <Timeline space={space} steps={go} />}
      <div className="split even">
        <section>
          <h3>Go, in this order</h3>
          <ol className="go">
            {go.map((s) => (
              <li key={s.id}>
                <b>{of(s.id).title}</b> <small>{s.id} · {at(start, s.start)} to {at(start, s.end)}</small>
                {s.after?.map((a) => <p key={a.id}><b>After {a.id}.</b> {a.why}</p>)}
                {s.one_way.map((o) => <p key={o} className="oneway"><b>One-way.</b> {o}</p>)}
                {s.findings.map((f, i) => <p key={i} className="warnline"><b>{f.title}.</b> {f.detail}</p>)}
              </li>
            ))}
          </ol>
          {!go.length && <p>Nothing in the queue can go safely.</p>}
        </section>
        <section>
          <h3>Wait</h3>
          {hold.map((h) => (
            <details key={h.id} className="held" open>
              <summary><b>{of(h.id).title}</b> <small>{h.id}</small></summary>
              {h.reasons.map((r, i) => {
                const hits = r.hits !== h.id ? `, ${r.hits} fails` : "";
                return i === 0
                  ? <FindingCard key={i} space={space} finding={r.finding} lead={r.finding.rule === "out" ? undefined : `Put ${r.place}${hits}:`} />
                  : <p key={i} className="also">Put {r.place}{hits}: {r.finding.title}.</p>;
              })}
              <p className={h.next.clear ? "fine" : "warnline"}>{h.next.text}</p>
            </details>
          ))}
          {!hold.length && <p>Nothing has to wait.</p>}
        </section>
      </div>
    </>
  );
}
