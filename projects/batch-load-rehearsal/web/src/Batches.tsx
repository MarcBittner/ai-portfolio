import { useEffect, useRef, useState } from "react";
import { call } from "./api";
import type { Note, Report, Work } from "./types";
import { day, eventText } from "./view";

export function Batches({ report, loaded, work, sql }: { report: Report; loaded: boolean; work: Work; sql: string }) {
  const [picked, setPicked] = useState("EB-26-0317");
  const [side, setSide] = useState<"before" | "after">("after");
  const [note, setNote] = useState<Note | null>(null);
  const [state, setState] = useState("");
  const asked = useRef(0);
  const batch = report.batches.find((b) => b.batch_id === picked) ?? report.batches[0];

  useEffect(() => { asked.current++; setNote(null); setState(""); }, [picked, loaded, report]);

  if (!batch) return null;
  const events = side === "after" ? batch.events_after : batch.events_before;
  const answer = side === "after" ? batch.after : batch.before;
  const inProduction = loaded ? batch.after : batch.before;

  function pick(id: string) {
    setPicked(id);
    if (window.matchMedia("(max-width: 820px)").matches) document.getElementById("life")?.scrollIntoView({ block: "start" });
  }

  async function write() {
    const mine = ++asked.current;
    setState("Writing…");
    setNote(null);
    try {
      const got = await call<Note>("/api/note", { files: work.files, rule: work.rule, decisions: work.decisions, loaded, batch_id: batch.batch_id });
      if (mine === asked.current) { setNote(got); setState(""); }
    } catch (e) {
      if (mine === asked.current) setState((e as Error).message);
    }
  }

  return (
    <section id="batches">
      <h2>3. What the table says about each batch</h2>
      <p>Press a batch to see its whole life, with the source row behind each step.</p>
      <div className="two wide">
        <div className="scroll">
          <table className="batches">
            <thead><tr><th>Batch</th><th>{loaded ? "Before the load" : "In production now"}</th><th>{loaded ? "In production now" : "After a normal run"}</th></tr></thead>
            <tbody>
              {report.batches.map((b) => {
                const wrong = report.runs.length > 0 && b.after?.answer !== b.should?.answer;
                const changed = b.before?.answer !== b.after?.answer;
                return (
                  <tr key={b.batch_id} className={b === batch ? "on" : ""}>
                    <td><button className="link" aria-pressed={b === batch} onClick={() => pick(b.batch_id)}>{b.batch_id}</button><small>{b.product}</small></td>
                    <td>{b.before?.answer ?? "Not in the table"}</td>
                    <td className={wrong ? "bad" : changed ? "changed" : ""}>
                      {report.rule_error ? "Not known, the rule stopped" : b.after?.answer ?? (b.before ? "Gone, order deleted" : "Not in the table")}
                      {wrong && !report.rule_error && <small>Wrong. The sources say: {b.should?.answer ?? "order deleted"}</small>}
                      {b.gaps.map((g) => <small key={g}>{g}</small>)}
                    </td>
                  </tr>);
              })}
            </tbody>
          </table>
        </div>
        <div className="life" id="life">
          <h3>{batch.batch_id}: {answer?.answer ?? (side === "after" && batch.before && !report.rule_error ? "gone, order deleted" : "not in the table")}</h3>
          <div className="row" role="group" aria-label="Which table">
            <button aria-pressed={side === "before"} onClick={() => setSide("before")}>{loaded ? "Before the load" : "In production now"}</button>
            <button aria-pressed={side === "after"} onClick={() => setSide("after")}>{loaded ? "In production now" : "After a normal run"}</button>
          </div>
          <ol>
            {events.map((e, i) => (
              <li key={i} className={e.over ? "over" : ""}>
                <time>{day(e.at)}</time>
                <span>{eventText(e)}{e.over && <b> Over the limit</b>}<small>{e.feed}, {e.record_id} version {e.version}, {e.source}</small></span>
              </li>))}
            {events.length === 0 && <li>No records.</li>}
          </ol>
          <button className="primary" disabled={!inProduction || state === "Writing…"} onClick={write}>Write the answer for the client</button>
          <p><small>Uses only what production holds now. {inProduction ? "" : "It holds no order for this batch."}</small></p>
          {state && <p role="status">{state}</p>}
          {note && (
            <div className="note">
              <p className="by">{note.by === "model" ? `Worded by a model (${note.label}), checked by code.` : `Fixed wording, no model text. ${note.why}`}</p>
              <p><b>{batch.batch_id}: {note.answer}.</b></p>
              {note.sentences.map((s, i) => <p key={i}>{s.text} <small>[{s.records.join(", ")}]</small></p>)}
              {note.gaps.map((g) => <p key={g}><b>Not known:</b> {g}</p>)}
              {note.sent && <details><summary>What the model was sent</summary><pre>{JSON.stringify(note.sent, null, 2)}</pre></details>}
            </div>)}
        </div>
      </div>
      <details><summary>Show the SQL that turns records into these answers</summary><pre>{sql}</pre></details>
    </section>
  );
}
