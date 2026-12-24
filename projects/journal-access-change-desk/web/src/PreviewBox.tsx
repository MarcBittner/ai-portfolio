import { useEffect, useRef, useState } from "react";
import * as api from "./api";
import type { Shared } from "./App";
import type { Change, Preview } from "./types";
import { change as difference, effectNames, day, groupHarms, many, number, publishLabel, rowsOfTotals, verdictLine } from "./view";

export type Trial = { change: Change; answer: Preview };

/** Asks for a preview and drops the answer if the desk or the question has moved on since. */
export function useTrial({ state, fail, calm }: Shared) {
  const [trial, setTrial] = useState<Trial>();
  const [busy, setBusy] = useState(false);
  const turn = useRef(0);
  const clear = () => { turn.current++; setTrial(undefined); setBusy(false); };
  useEffect(clear, [state.stamp]);
  const run = async (change: Change) => {
    const mine = ++turn.current;
    calm();
    setTrial(undefined);
    setBusy(true);
    try {
      const answer = await api.preview(state.stamp, change);
      if (mine === turn.current) setTrial({ change, answer });
    } catch (e) {
      if (mine === turn.current) fail(e);
    } finally {
      if (mine === turn.current) setBusy(false);
    }
  };
  return { trial, busy, run, clear };
}

const minimum = 15;

export function PreviewBox({ trial, state, update, fail }: Shared & { trial: Trial }) {
  const [reason, setReason] = useState("");
  const [sending, setSending] = useState(false);
  const box = useRef<HTMLElement>(null);
  const { answer: p, change } = trial;
  useEffect(() => {
    setReason("");
    // The verdict is the first line, so a box taller than the screen is shown from its top.
    const tall = (box.current?.offsetHeight ?? 0) > window.innerHeight - 40;
    box.current?.scrollIntoView({ block: tall ? "start" : "nearest", behavior: "smooth" });
  }, [trial]);

  const publish = async () => {
    setSending(true);
    try {
      const next = await api.publish(state.stamp, change, reason);
      update(next, `Version ${next.version} is published: ${p.what}.`);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (e) { fail(e); window.scrollTo({ top: 0, behavior: "smooth" }); } finally { setSending(false); }
  };

  return (
    <section className={`preview ${p.blocked ? "stop" : "pass"}`} ref={box} aria-label="Preview">
      <h3>{verdictLine(p)}</h3>
      <p className="soft">{p.what}. The same week, replayed as if this were live.</p>
      <div className="scroll">
        <table className="numbers">
          <thead><tr><th>Reads in the week</th><th>Now</th><th>After</th><th>Difference</th></tr></thead>
          <tbody>
            {rowsOfTotals.filter((r) => r.key !== "unproven" || p.after.unproven + p.before.unproven > 0).map((r) => {
              const [a, b] = [p.before[r.key], p.after[r.key]];
              return <tr key={r.key}><td>{r.label}</td><td>{number(a)}</td><td>{number(b)}</td><td className={!r.wrong || a === b ? "" : b > a ? "worse" : "better"}>{difference(a, b)}</td></tr>;
            })}
          </tbody>
        </table>
      </div>
      {p.harms.length > 0 && <>
        <h4>What it would break</h4>
        {groupHarms(p.harms).map((g) => (
          <div key={g.kind} className="harm">
            <h5>{effectNames[g.kind]}</h5>
            <ul>{g.libraries.map((l) => (
              <li key={l.who}><b>{l.who}</b>{l.reads > 0 && `, ${many(l.reads, "read")}`}: {l.lines.map((x) => x.what).join("; ")}.
                {[...new Set(l.lines.map((x) => x.why))].slice(0, 1).map((why) => <span key={why} className="why">{why}</span>)}</li>
            ))}</ul>
          </div>
        ))}
      </>}
      {p.gains.length > 0 && <>
        <h4>What it would repair</h4>
        <ul className="gains">{p.gains.map((g, i) => <li key={i}><b>{g.who}</b>: {number(g.reads)} {g.kind === "letIn" ? "paid reads open" : "unpaid reads close"} ({g.what})</li>)}</ul>
      </>}
      <p className="soft">Besides the logged reads, the desk tried each library with each title and issue date, as of {day(state.to)}. Later days are not checked.</p>
      {p.unseen && <p className="soft">{p.unseen}</p>}
      {p.blocked ? (
        <div className="force">
          <label>To publish it anyway, write why. The reason stays in the version history.
            <input value={reason} maxLength={400} onChange={(e) => setReason(e.target.value)} />
          </label>
          <button disabled={sending || reason.trim().length < minimum} onClick={publish}>Publish anyway</button>
          {reason.trim().length > 0 && reason.trim().length < minimum && <span className="soft">{minimum - reason.trim().length} more characters</span>}
        </div>
      ) : <button className="main" disabled={sending} onClick={publish}>{publishLabel(state.version + 1)}</button>}
    </section>
  );
}
