import { useEffect, useRef, useState } from "react";
import { call, usePost, type ScoreData, type Verdict } from "./api";
import type { Shared } from "./main";
import type { Pointer } from "./store";

const SAYS: Record<Verdict, string> = { callback: "Call back", ask: "Ask first", lawyer: "Lawyer reads", declined: "Turn-down stands" };

export function Score({ setup, state, change }: Shared) {
  const [allowed, setAllowed] = useState(0);
  const [minutes, setMinutes] = useState(12);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const alive = useRef(true);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
  const ids = new Set(setup.past.map((c) => c.id));
  const readings = Object.fromEntries(Object.entries(state.readings).filter(([k]) => ids.has(k)));
  const byModel = Object.keys(readings).length;
  const { data, error } = usePost<ScoreData>("/api/score", { readings, allowed_misses: allowed, minutes });
  if (!data) return <p className="wait">{error ?? "Running the 40 past calls."}</p>;
  const a = data.ask, t = data.trust, stood = a.calls - a.reviewed;

  async function withModel() {
    setBusy(true);
    let done = 0;
    for (const c of setup.past) {
      setNote(`The model has read ${done} of ${setup.past.length} calls.`);
      try {
        const got = await call<{ reading: Pointer[] | null; note: string }>("/api/read", { call_id: c.id });
        if (!alive.current) return;
        if (!got.reading) {
          setNote(done ? `Stopped after ${done} calls. ${got.note} The other calls keep the plain rules.` : `${got.note.split(".")[0]}. The score below is from the plain rules.`);
          setBusy(false);
          return;
        }
        change((s) => ({ ...s, readings: { ...s.readings, [c.id]: got.reading! } }));
        done++;
      } catch (e) {
        if (alive.current) { setNote((e as Error).message); setBusy(false); }
        return;
      }
    }
    setNote(`The model has read all ${done} calls.`);
    setBusy(false);
  }

  const back = () => change((s) => ({ ...s, readings: Object.fromEntries(Object.entries(s.readings).filter(([k]) => !ids.has(k))) }));
  const wrongs = setup.past.filter((c) => a.missed.includes(c.id) || a.needless.includes(c.id));
  return (
    <>
      <h1>The check found {a.found} of {a.wrong} callers who were wrongly turned away</h1>
      <p className="note">It ran on {a.calls} invented past calls. Each has the answer a lawyer should give, written down before the check was built. The set is packed with hard calls, and one author wrote the calls, the answers and the rules. It shows how to measure the check. It does not predict results on real calls.</p>

      <div className="scroll"><table>
        <thead><tr><th>Way of working</th><th>Calls a person reads</th><th>Wrong turn-downs found</th><th>Missed</th><th>Read for nothing</th></tr></thead>
        <tbody>
          <tr><td>Leave turn-downs alone</td><td>0</td><td>0 of {a.wrong}</td><td>{a.wrong}</td><td>0</td></tr>
          <tr><td>Read {a.reviewed} calls picked at random</td><td>{a.reviewed}</td><td>{a.random} of {a.wrong} on average</td><td>{(a.wrong - a.random).toFixed(1)}</td><td>{(a.reviewed - a.random).toFixed(1)}</td></tr>
          <tr><td>This check, but unsure calls stay turned down</td><td>{t.reviewed}</td><td>{t.found} of {t.wrong}</td><td>{t.missed.length}</td><td>{t.needless.length}</td></tr>
          <tr className="us"><td>This check, unsure calls get one question</td><td>{a.reviewed}</td><td>{a.found} of {a.wrong}</td><td>{a.missed.length}</td><td>{a.needless.length}</td></tr>
        </tbody></table></div>

      <section className={data.advice.go ? "verdict callback" : "verdict ask"} role="status">
        <h2>{data.advice.go ? "It may close calls on its own" : "Not on its own yet"}</h2>
        <p>{data.advice.text}</p>
        <p>Reading the {a.reviewed} flagged calls takes {data.advice.minutes} minutes. Reading all {a.calls} takes {data.advice.minutes_all}.</p>
        <div className="knobs">
          <label>Wrong turn-downs you allow
            <select value={allowed} onChange={(e) => setAllowed(+e.target.value)}>{[0, 1, 2, 3, 4, 5].map((n) => <option key={n}>{n}</option>)}</select></label>
          <label>Minutes to read one call
            <select value={minutes} onChange={(e) => setMinutes(+e.target.value)}>{[5, 8, 12, 15, 20, 30].map((n) => <option key={n}>{n}</option>)}</select></label>
        </div>
      </section>

      <div className="reader">
        <p><b>{byModel ? `${byModel} of ${a.calls} calls read by a model, the rest by plain rules.` : "All calls read by plain rules, no model."}</b> {note}</p>
        <button className="quiet" disabled={busy} onClick={withModel}>Run the test with the model</button>
        {byModel > 0 && !busy && <button className="quiet" onClick={() => { back(); setNote(""); }}>Use plain rules</button>}
      </div>

      <h2>Where it went wrong <span>{wrongs.length}</span></h2>
      <p className="note">{a.missed.length} missed, {a.needless.length} read for nothing. {stood} turn-downs stood. Open one to see why.</p>
      <ul className="rows">
        {wrongs.map((c) => (
          <li key={c.id} className={a.missed.includes(c.id) ? "missed" : "lawyer"}><a href={`#/call/${c.id}`}>
            <div className="who"><b>{a.missed.includes(c.id) ? "Missed" : "Read for nothing"}</b><small>Call {c.id}</small></div>
            <div className="what"><p>{c.label_why}</p></div>
            <div className="due"><small>Lawyer: {SAYS[c.label!].toLowerCase()}</small><small>Check: {SAYS[data.verdicts[c.id]].toLowerCase()}</small></div>
          </a></li>))}
      </ul>
    </>
  );
}
