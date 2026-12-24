import { useState } from "react";
import { answer, batchOf, send, type Asked, type Desk } from "./desk";
import { approvedFor } from "./engine/check";
import { readForm } from "./engine/glossary";
import { LANGUAGE } from "./engine/text";
import type { Form } from "./engine/types";

interface Props { desk: Desk; q: Asked; change: (f: (d: Desk) => Desk, told?: string) => void; go: (id: number) => void; cost: (words: number) => string }
interface Choice { id: string; entryId: string; form: Form; label: string }

const Lines = ({ ids, go }: { ids: number[]; go: (id: number) => void }) => (
  <>{ids.map((id) => <button key={id} className="link num" aria-label={`Go to line ${id}`} onClick={() => go(id)}>{id}</button>)}</>
);

export function QuestionCard({ desk, q, change, go, cost }: Props) {
  const b = batchOf(desk);
  const entries = q.entryIds.map((id) => b.entries.find((e) => e.id === id)!);
  const [text, setText] = useState(q.text);
  const [picked, setPicked] = useState("0");
  const [other, setOther] = useState("");
  const [otherFor, setOtherFor] = useState(q.entryIds[0]);
  const [copied, setCopied] = useState("");
  const word = approvedFor(b, entries[0])?.base ?? "";

  const choices: Choice[] = q.kind === "reading"
    ? entries.map((e, i) => ({ id: String(i), entryId: e.id, form: { base: "" }, label: `It means ${e.reading || e.approved?.base}` }))
    : [
      ...entries.flatMap((e) => e.options.map((form) => ({ entryId: e.id, form, label: `“${e.term}” becomes ${form.base}` }))),
      ...(q.kind === "term" ? [{ entryId: entries[0].id, form: approvedFor(b, entries[0])!, label: `Both stay ${word}` }] : []),
    ].map((c, i) => ({ ...c, id: String(i) }));
  const chosen = choices.find((c) => c.id === picked);
  const own = readForm(other);
  const ready = chosen ?? (own && { entryId: otherFor, form: own });

  const title = q.kind === "reading" ? <>Line {q.lineIds[0]}: what does “{q.term}” mean here?</>
    : q.kind === "no-word" ? <>No approved word for “{entries[0].term}”</>
      : <>{entries.map((e) => `“${e.term}”`).join(" and ")} have one {LANGUAGE[desk.locale]} word: <span lang={desk.locale}>{q.status === "answered" ? q.report!.oldWord : word}</span></>;
  const r = q.report;

  return (
    <article className={`question ${q.status}`}>
      <h3>{title}</h3>
      {q.status !== "answered" && (
        <p>It touches {q.lineIds.length === 1 ? "line" : "lines"} <Lines ids={q.lineIds} go={go} />. {q.kind === "reading"
          ? `Until the answer comes, the line uses the meaning “${entries[0].reading || entries[0].approved?.base}”.` : "Go on and confirm them. The answer brings back only those that must change."}</p>
      )}
      {q.status === "new" && (
        <>
          <textarea aria-label="Question to the project team" rows={8} value={text} maxLength={2000} onChange={(e) => setText(e.target.value)} />
          <div className="row">
            <button disabled={!text.trim()} onClick={() => change((d) => send(d, { ...q, text }))}>Send question</button>
            <button className="quiet" onClick={() => navigator.clipboard.writeText(text).then(() => setCopied("Copied."), () => setCopied("The browser refused. Select the text and copy it."))}>Copy text</button>
            <span className="dim" role="status">{copied}</span>
          </div>
        </>
      )}
      {q.status === "sent" && (
        <form onSubmit={(e) => { e.preventDefault(); if (!ready) return; change((d) => answer(d, q, ready.entryId, ready.form), "Answer received."); }}>
          <p className="sent">{q.text}</p>
          <fieldset>
            <legend>In this demo you also play the project team. What do they answer?</legend>
            {choices.map((c) => <label key={c.id}><input type="radio" name={q.id} checked={picked === c.id} onChange={() => setPicked(c.id)} /> {c.label}</label>)}
            {q.kind !== "reading" && (
              <label className="other"><input type="radio" name={q.id} checked={!chosen} onChange={() => setPicked("own")} /> Another word
                {!chosen && (
                  <span className="row">
                    {entries.length > 1 && <select aria-label="Term that changes" value={otherFor} onChange={(e) => setOtherFor(e.target.value)}>{entries.map((e) => <option key={e.id} value={e.id}>{e.term}</option>)}</select>}
                    <input aria-label="New word" lang={desk.locale} placeholder="Word (f; plural)" maxLength={80} value={other} onChange={(e) => setOther(e.target.value)} />
                  </span>
                )}
              </label>
            )}
          </fieldset>
          <button disabled={!ready}>Receive this answer</button>
        </form>
      )}
      {q.status === "answered" && r && (
        <div className="report" role="status">
          <p><b>Answer:</b> {q.answer}</p>
          {r.reopened.length ? <p><b>{r.reopened.length} confirmed {r.reopened.length === 1 ? "line" : "lines"} came back:</b> <Lines ids={r.reopened} go={go} /> That is {cost(r.reopenedWords)}.</p>
            : <p><b>No confirmed line came back.</b></p>}
          {r.alsoOpen.length > 0 && <p>Not confirmed yet, and also in need of the new word: <Lines ids={r.alsoOpen} go={go} /></p>}
          {r.searchHits.length > 0 && (
            <p className="search">A plain search for “{r.oldWord}” finds {r.searchHits.length} {r.searchHits.length === 1 ? "line" : "lines"}. {r.falseHits.length > 0
              && <>{r.falseHits.length} of them must stay as they are, because there the word does not stand for “{r.term}”: <Lines ids={r.falseHits} go={go} /> </>}{r.rightHits.length > 0
              && <>{r.rightHits.length} already {r.rightHits.length === 1 ? "passes" : "pass"} the check: <Lines ids={r.rightHits} go={go} /></>}{!r.falseHits.length && !r.rightHits.length && "All of them need the change."}</p>
          )}
        </div>
      )}
    </article>
  );
}
