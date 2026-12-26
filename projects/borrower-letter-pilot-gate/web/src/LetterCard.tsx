import { useEffect, useRef, useState } from "react";
import { call } from "./api";
import { NAMES, isIn, outcome } from "./flow";
import type { Answer, Deadline, Letter } from "./types";

interface Props {
  letter: Letter; answer: Answer; onClose: () => void; onTeach: (words: string) => void; onNext?: () => void; busy: boolean; error: string;
}

function Marked({ text, quote }: { text: string; quote: string }) {
  const at = quote ? text.toLowerCase().indexOf(quote.toLowerCase()) : -1;
  if (at < 0) return <>{text}</>;
  return <>{text.slice(0, at)}<mark>{text.slice(at, at + quote.length)}</mark>{text.slice(at + quote.length)}</>;
}

export default function LetterCard({ letter, answer, onClose, onTeach, onNext, busy, error }: Props) {
  const box = useRef<HTMLDialogElement>(null);
  const [words, setWords] = useState(letter.words);
  const [due, setDue] = useState<Deadline[]>([]);
  useEffect(() => { if (!box.current?.open) box.current?.showModal(); }, []);
  useEffect(() => {
    let live = true;
    setWords(letter.words);
    setDue([]);
    if (letter.clock) {
      call<Deadline[]>(`deadlines?clock=${letter.clock}&received=${letter.received}`).then((d) => live && setDue(d)).catch(() => {});
    }
    return () => { live = false; };
  }, [letter]);
  const result = outcome(letter.truth, answer.route);
  const usable = isIn(words, letter.text);
  const day = (d: string) => new Date(`${d}T12:00:00`).toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric", year: "numeric" });
  return (
    <dialog ref={box} onClose={onClose} aria-labelledby="letter-title">
      <div className="row between">
        <h2 id="letter-title">Letter {letter.id}</h2>
        <button className="quiet" onClick={() => box.current?.close()}>Close</button>
      </div>
      <p className="small">Received {day(letter.received)}</p>
      <blockquote><Marked text={letter.text} quote={answer.quote} /></blockquote>
      <dl>
        <dt>It is</dt><dd><b>{NAMES[letter.truth]}</b>{letter.why && <>. {letter.why}</>}</dd>
        <dt>It was filed as</dt>
        <dd><b>{NAMES[answer.route]}</b> <span className={`tag ${result === "Right" ? "ok" : result === "Missed clock" ? "bad" : "warn"}`}>{result}</span>
          <br />{answer.quote ? <>because of the words “{answer.quote}”.</> : answer.note}</dd>
        {due.length > 0 && <><dt>Deadlines</dt><dd>
          <ul className="due">{due.map((d) => <li key={d.what}>{d.what}: <b>{day(d.due)}</b> <span className="small">({d.days} business days, {d.rule})</span></li>)}</ul>
          {result === "Missed clock" && <p className="alarm">Filed as ordinary mail, nobody starts this clock.</p>}
        </dd></>}
      </dl>
      {result !== "Right" && (
        <form className="teach" onSubmit={(e) => { e.preventDefault(); if (usable) onTeach(words); }}>
          <label>Words in this letter that show it is: {NAMES[letter.truth]}
            <input value={words} maxLength={80} onChange={(e) => setWords(e.target.value)} />
          </label>
          <button className="main" disabled={!usable || busy}>Teach these words</button>
          {!usable && <p className="small">{words.trim() ? "These are not whole words from the letter." : "Copy a few words from the letter."}</p>}
        </form>
      )}
      {error && <p className="alarm" role="alert">{error}</p>}
      {onNext && <button onClick={onNext}>Next letter that went wrong</button>}
    </dialog>
  );
}
