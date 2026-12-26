import { useState } from "react";
import { Sql } from "./Findings";
import type { AnswerRow, Exercise, Report, Typed } from "./model";

const FROM: Record<Typed["source"], string> = { rule: "rule", pilot: "tester", model: "model", you: "you" };
const FACT: Record<AnswerRow["group"], string> = {
  "wrong passes": "wrong", "right fails": "right", guess: "fair guess", "no log tells": "not decided", fair: "right",
  "wrong fails": "wrong", "right passes": "right", "does not run": "does not run",
};

export function Answers({ ex, report, busy, add, suggest }: {
  ex: Exercise; report: Report; busy: boolean; add: (a: Typed[]) => void; suggest: () => Promise<{ answers: Typed[]; note: string }>;
}) {
  const [sql, setSql] = useState("");
  const [note, setNote] = useState("");
  const [asking, setAsking] = useState(false);
  const [all, setAll] = useState(false);
  const [typed, setTyped] = useState("");
  const [fresh, setFresh] = useState<string[]>([]);
  const own = report.answers.find((a) => a.source === "you" && a.sql === typed);
  const mine = report.answers.filter((a) => a.source !== "rule" || ex.answers.some((x) => x.sql === a.sql)).length;
  const run = () => {
    const text = sql.trim();
    if (!text) return setNote("Type a query first.");
    setTyped(text);
    setNote("");
    if (ex.answers.some((a) => a.sql === text)) return;
    add([{ label: `Your answer ${ex.answers.filter((a) => a.source === "you").length + 1}`, sql: text, source: "you" }]);
    setSql("");
  };
  const ask = async () => {
    setAsking(true);
    setTyped("");
    setNote("Asking for more answers…");
    try {
      const r = await suggest();
      setNote(r.note);
      if (r.answers.length) { setFresh(r.answers.map((a) => a.sql)); setAll(true); add(r.answers); }
    } catch (e) { setNote((e as Error).message); }
    setAsking(false);
  };
  const shown = all ? report.answers : report.answers.slice(0, 8);
  return (
    <section className="answers">
      <h2>What learners will type</h2>
      <p>A rule writes these from the model answer: common mistakes, and other ways to write the same. {mine > 0 && `${mine} came from people or a model. `}
        Each one ran on the logs that the {report.waiting ? "repaired" : "model"} answer gets right. What differs from the {report.waiting ? "repaired" : "model"} answer is marked.</p>
      <div className="scroll">
        <table className="wide">
          <thead><tr><th>Learner</th><th>Checker says</th><th>In fact</th><th>Why</th></tr></thead>
          <tbody>
            {shown.map((a) => (
              <tr key={a.sql + a.label} className={a.group === "wrong passes" || a.group === "right fails" ? "alarm" : ""}>
                <td>
                  <details>
                    <summary>{a.label} <small className="tag">{FROM[a.source]}</small>{fresh.includes(a.sql) && <> <small className="tag new">new</small></>}</summary>
                    <Sql from={report.reference} text={a.sql} />
                  </details>
                </td>
                <td data-label="Checker says">{a.checker}</td><td data-label="In fact">{FACT[a.group]}</td><td>{a.why || "Right in all logs."}</td>
              </tr>
            ))}
            {!shown.length && <tr><td colSpan={4}>Answers appear here once the model answer solves its own lesson log.</td></tr>}
          </tbody>
        </table>
      </div>
      {report.answers.length > 8 && <button onClick={() => setAll(!all)}>{all ? "Show the first 8" : `Show all ${report.answers.length}`}</button>}
      <div className="try">
        <label>Answer it like a learner
          <textarea value={sql} maxLength={4000} rows={4} spellCheck={false} onChange={(e) => setSql(e.target.value)}
            placeholder={`SELECT ... FROM ${ex.table}`} /></label>
        <div className="buttons">
          <button className="main" disabled={busy} onClick={run}>Run this answer</button>
          <button disabled={busy || asking} onClick={() => void ask()}>Suggest more answers</button>
        </div>
        <div role="status">
          {note && <p>{note}</p>}
          {typed && !busy && (own
            ? <p className={own.group === "wrong passes" || own.group === "right fails" ? "result alarm" : "result"}>
              <b>{own.label}: {own.group === "does not run" ? "it does not run" : `the checker says ${own.checker}, in fact it is ${FACT[own.group]}`}.</b> {own.why || "Right in all logs."}</p>
            : <p className="result">{report.answers.length ? "This is the same query as the model answer or a row in the table."
              : "The bench can judge this once the model answer solves its own lesson log."}</p>)}
        </div>
      </div>
    </section>
  );
}
