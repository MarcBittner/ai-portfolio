import { useEffect, useState } from "react";
import { call } from "./api";
import { moved, verdict } from "./logic";
import type { Desk, Offer, Replay } from "./types";
import { Diff } from "./ui";

function useAnswer<T>(path: string, body: unknown, key: string) {
  const [answer, setAnswer] = useState<T | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const [again, setAgain] = useState(0);
  useEffect(() => {
    let live = true;
    setAnswer(null);
    setFailed(null);
    call<T>(path, body).then((a) => { if (live) setAnswer(a); }, (e: Error) => { if (live) setFailed(e.message); });
    return () => { live = false; };
  }, [path, key, again]);
  return { answer, failed, retry: () => setAgain(again + 1) };
}

function Failed({ text, retry }: { text: string; retry: () => void }) {
  return <><p className="error" role="alert">{text}</p><button onClick={retry}>Try again</button></>;
}

const nth = (n: number) => (n === 1 ? "" : n === 2 ? "second delivery" : "third delivery");

export function ReplayPage({ desk, trial }: { desk: Desk; trial: string }) {
  const { answer: r, failed, retry } = useAnswer<Replay>("/api/replay", { ...desk.input, trial }, trial + desk.input.source + desk.input.schema + desk.input.events);
  return (
    <>
      <p><a href="#/">Back to the trials</a></p>
      <h1>{r?.name ?? "Replay"}</h1>
      {failed && <Failed text={failed} retry={retry} />}
      {!r && !failed && <p>Running this trial again…</p>}
      {r && <>
        <p className="lead">{r.how}</p>
        <section className={`card verdict ${r.says.length ? "keep" : "switch"}`}>
          <h2><i aria-hidden="true">{r.says.length ? "✕" : "✓"}</i> {r.says.length ? "Ends wrong" : "Ends right"}</h2>
          {r.says.length ? <ul>{r.says.map((s) => <li key={s}>{s}</li>)}</ul> : <p>The tables and messages are the same as in a run without trouble.</p>}
          {r.says.length > 0 && trial.startsWith("pair:") && <p className="muted">Either order would be right, one event fully after the other. This is the difference to the closer one.</p>}
          <div className="buttons">{desk.report.merge ? <a className="button primary" href="#/">Back to the trials</a> : <a className="button primary" href="#/repair">Show the next repair</a>}</div>
        </section>
        <div className="scroll card flush"><table className="steps stack">
          <thead><tr><th>Consumer, event</th><th>Line</th><th>Step</th><th>Result</th><th>Saved in the database</th></tr></thead>
          <tbody>{r.steps.map((s, i) => (
            <tr key={i} className={s.mark}>
              <td className="nowrap"><span className={`who ${s.consumer}`}>{s.consumer}</span>{s.event}{s.attempt > 1 && <small> {nth(s.attempt)}</small>}</td>
              <td data-l={s.line ? "Line" : undefined}>{s.line || ""}</td>
              <td><code>{s.what}</code></td>
              <td>{s.result}</td>
              <td>{s.saved.length > 0 && s.saved.map((x) => <div key={x}>{x}</div>)}</td>
            </tr>))}</tbody>
        </table></div>
      </>}
    </>
  );
}

export function RepairPage({ desk, take, busy }: { desk: Desk; take: (o: Offer) => void; busy: boolean }) {
  const { answer: o, failed, retry } = useAnswer<Offer>("/api/repair", desk.input, desk.input.source + desk.input.schema + desk.input.events);
  return (
    <>
      <p><a href="#/">Back to the trials</a></p>
      <h1>{o ? o.title ?? "No repair to offer" : "Next repair"}</h1>
      {failed && <Failed text={failed} retry={retry} />}
      {!o && !failed && <p>Writing a repair and running it through all trials…</p>}
      {o && !o.source && <p className="lead">{o.note}</p>}
      {o && o.source && o.after && <>
        <p className="lead">{o.why}</p>
        <p className="note">{o.by === "model" ? "Written by the language model. " : ""}{o.note} The bench has run it: it does the same job without trouble, and settles what is green below.</p>
        <div className="columns">
          <section className="card">
            <h2>What changes</h2>
            <Diff lines={o.diff!} />
            {o.tables!.length > 0 && <><h2>New tables</h2><Diff lines={o.tables!} /></>}
          </section>
          <section className="card">
            <h2>Wrong ends</h2>
            <div className="scroll"><table>
              <thead><tr><th>Trouble</th><th>Before</th><th>After</th></tr></thead>
              <tbody>{moved(o.before, o.after).map((m) => <tr key={m.name}><td>{m.name}</td><td className="nowrap">{m.before}</td><td className={m.settled ? "good" : "bad"}>{m.after}</td></tr>)}</tbody>
            </table></div>
            <p style={{ marginTop: 12 }}>{o.after.merge ? `${verdict(o.after)}.` : "What is still red needs a further repair. Its numbers can rise, as the repair changes the number of steps."}</p>
            <div className="buttons"><button className="primary" disabled={busy} onClick={() => take(o)}>Take this repair</button><a className="button" href="#/">Leave it</a></div>
          </section>
        </div>
      </>}
    </>
  );
}
