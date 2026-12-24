import { useState } from "react";
import { month } from "./App";
import { call } from "./api";
import { OUTCOME } from "./Cases";
import type { Reply, Review, State } from "./types";
import { eventName, place, when } from "./view";

export function Replies({ state, review, change, keep, open }: {
  state: State; review: Review; keep: (reply: Reply, asked: State) => void; change: (part: Partial<State>) => void; open: (id: string) => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const read = async () => {
    setBusy(true);
    setError("");
    try {
      const { contract, cases, events } = month(state);
      keep(await call<Reply>("/api/reply", { contract, cases, events, reply: state.reply }), state);
    } catch (e) {
      setError((e as Error).message);
    }
    setBusy(false);
  };
  const settle = (index: number, proof: string) => state.found &&
    change({ found: { ...state.found, rows: state.found.rows.map((r, i) => (i === index ? { ...r, proof } : r)) } });
  const found = state.found;
  return (
    <section>
      <h2>What the provider wrote back</h2>
      <p>Paste their answer. Each time they claim becomes a row for you to check. No ruling moves until you find the same
        event in your own phone log, pager or mailbox.</p>
      <label className="block">Reply (times in UTC)
        <textarea rows={12} maxLength={8000} disabled={busy} value={state.reply} onChange={(e) => change({ reply: e.target.value, found: null })} />
      </label>
      <button onClick={read} disabled={busy || !state.reply.trim()}>{busy ? "Reading..." : "Read the reply"}</button>
      {error && <p className="error" role="alert">{error}</p>}
      {found && <>
        <p className="source">Read by: <b>{found.source}</b>. Every row was checked against the text.</p>
        {found.rows.length === 0 && <p>No claim with a case number and a time was found.</p>}
        {found.rows.map((r, i) => {
          const c = review.cases.find((x) => x.id === r.case);
          const settled = r.proof !== "claimed";
          return (
            <div className="claim" key={`${r.case}${r.time}${r.event}`}>
              <div>
                <button className="link" onClick={() => open(r.case)}>{r.case}</button>{" "}
                {eventName(r)}, {when(r.time, review.time_zone)} {place(review.time_zone)} time{r.reference && `, record ${r.reference}`}
                <q>{r.quote}</q>
                <p>{r.proof === "confirmed" ? <>You found it in our record. The ruling is now <b>{c && OUTCOME[c.outcome]}</b>.</>
                  : r.proof === "refused" ? <>Not in our record, so it does not count. The ruling is <b>{c && OUTCOME[c.outcome]}</b>.</>
                    : c?.if_confirmed && c.if_confirmed !== c.outcome
                      ? <>If our record agrees, the ruling changes from <b>{OUTCOME[c.outcome]}</b> to <b>{OUTCOME[c.if_confirmed]}</b>.</>
                      : <>Even if it is true, the ruling stays <b>{c && OUTCOME[c.outcome]}</b>. {c?.if_confirmed_why}</>}</p>
              </div>
              <div className="settle">
                {settled ? <button className="quiet" onClick={() => settle(i, "claimed")}>Undo</button> : <>
                  <button onClick={() => settle(i, "confirmed")}>Our record agrees</button>
                  <button className="quiet" onClick={() => settle(i, "refused")}>Not in our record</button></>}
              </div>
            </div>);
        })}
        {found.dropped.length > 0 && <>
          <h3>Dropped, because the text does not support it</h3>
          <ul>{found.dropped.map((d) => <li key={d}>{d}</li>)}</ul></>}
      </>}
    </section>
  );
}
