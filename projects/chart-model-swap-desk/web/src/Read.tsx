import { useEffect, useState } from "react";
import { call } from "./api";
import { pieces, whoWasRight } from "./logic";
import type { Answer, Case, Marks, Question } from "./types";
import { Badge, once, type PageProps } from "./ui";

const SAY: Record<Answer, string> = { yes: "Yes", no: "No", unclear: "The note does not say" };

function Note({ q, c }: { q: Question; c: Case }) {
  const [marks, setMarks] = useState<Marks | null>(null);
  useEffect(() => {
    let live = true;
    setMarks(null);
    if (c.text) call<Marks>("/api/mark", { text: c.text, ask: q.ask || q.name, rule: q.rule, words: q.words }).then((m) => { if (live) setMarks(m); }, () => { /* the note is readable without marks */ });
    return () => { live = false; };
  }, [c.id, c.text, q]);
  if (!c.text) return <p className="note">Your table has no text for this chart. Look up {c.id} in the record.</p>;
  return (
    <>
      <blockquote>{pieces(c.text, marks?.spans ?? []).map((p, i) => (p.marked ? <mark key={i}>{p.text}</mark> : <span key={i}>{p.text}</span>))}</blockquote>
      <p className="muted small">{!marks ? "\u00a0" : marks.by === "model" ? "Sentences marked by the language model, checked word for word against the note. It gives no answer."
        : q.words.length ? `Words marked from a fixed list, no language model. ${marks.why}` : `Nothing marked. ${marks.why}`}</p>
    </>
  );
}

export function Read({ id, desk, review, busy, run }: PageProps & { id: string }) {
  const q = desk.questions.find((x) => x.id === id), l = review.questions.find((x) => x.id === id);
  if (!q || !l) return <><h1>This question is not on the desk</h1><p>It was removed, or the sample was reset. <a href="#/">Back to the swap</a></p></>;
  const put = (chart: string, answer: Answer | null, what: string) => run((now) => ({
    ...now, questions: now.questions.map((x) => (x.id === id ? { ...x, cases: x.cases.map((c) => (c.id === chart ? { ...c, answer } : c)) } : x)),
  }), what);
  const c = q.cases.find((x) => x.id === l.next);
  const read = q.cases.filter((x) => x.answer !== null);
  const other = review.questions.find((x) => x.id !== id && x.verdict === null && x.next);
  const done = l.verdict !== null;

  return (
    <>
      <p><a className="back" href="#/">Back to the swap</a></p>
      <h1>{q.ask || q.name}</h1>
      {q.rule && <p className="lead"><b>Rule:</b> {q.rule}</p>}

      {c && !done && (
        <section className="card chart">
          <div className="line"><h2>Chart {c.id}</h2><span className="muted">{l.read} read, {l.unread} left at most</span></div>
          <Note q={q} c={c} />
          <p>One model says yes, the other says no. You see which was which when the verdict is fixed.</p>
          <div className="buttons">
            {(["yes", "no", "unclear"] as const).map((a) => <button key={a} className="answer" disabled={busy} onClick={once(() => void put(c.id, a, `Chart ${c.id}: ${SAY[a]}`))}>{SAY[a]}</button>)}
          </div>
          {q.cases.some((x) => x.answer === null && x.sample_answer) && <div className="buttons">
            <button disabled={busy} onClick={() => void run(async (now) => {
              const filled = await call<Question>("/api/fill", { question: now.questions.find((x) => x.id === id), settings: now.settings });
              return { ...now, questions: now.questions.map((x) => (x.id === id ? filled : x)) };
            }, "Read on with the sample reader's answers")}>Read on with the sample reader's answers</button>
            <span className="muted">An invented clinician. Stops as soon as the verdict is fixed.</span>
          </div>}
        </section>
      )}

      {(done || !c) && (
        <section className={`card verdict ${l.verdict ?? "none"}`}>
          <p><Badge look={l} /></p>
          <p className="lead">{l.why}</p>
          {done && l.unread > 0 && <p><b>{l.unread} of {l.disagreements} disagreements stay unread.</b> However they turned out, the verdict would be the same.</p>}
          {l.words.length > 0 && <p><b>A lead for the fix:</b> {l.words.map((w) => `“${w.word}” is in ${w.misses} of ${w.of_misses} notes the candidate missed and in ${w.others} of ${w.of_others} others`).join("; ")}. It is a pattern, not a proven cause.</p>}
          <p>{other ? <a className="button primary" href={`#/q/${other.id}`}>Next question: {desk.questions.find((x) => x.id === other.id)!.name}</a> : <a className="button primary" href="#/note">Open the release note</a>}</p>
        </section>
      )}

      {read.length > 0 && (
        <section className="card">
          <h2>Charts read</h2>
          <p className="muted">Change an answer and the verdict is worked out again.</p>
          <div className="scroll"><table className="charts">
            <thead><tr><th>Chart</th><th>Right answer</th>{done && <th>Who was right</th>}<th>Note</th></tr></thead>
            <tbody>{read.map((x) => (
              <tr key={x.id}>
                <th scope="row">{x.id}</th>
                <td><select aria-label={`Right answer for ${x.id}`} disabled={busy} value={x.answer!} onChange={(e) => void put(x.id, e.target.value === "" ? null : e.target.value as Answer, `Chart ${x.id} changed`)}>
                  <option value="yes">Yes</option><option value="no">No</option><option value="unclear">Note does not say</option><option value="">Not read</option>
                </select></td>
                {done && <td>{whoWasRight(q, x) === "open" ? "Not known" : whoWasRight(q, x)}</td>}
                <td className="text">{x.text || "No text in the table"}</td>
              </tr>
            ))}</tbody>
          </table></div>
        </section>
      )}
    </>
  );
}
