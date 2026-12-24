import { useState } from "react";
import { plural } from "./desk";
import type { Answer, Call, Question } from "./types";

export function QuestionCard({ q, must, busy, calls, onAnswer }: { q: Question; must: boolean; busy: boolean; calls: Call[]; onAnswer: (a: Answer) => void }) {
  const [value, setValue] = useState(q.options[0]?.value ?? "");
  const [sign, setSign] = useState("");
  const mine = calls.filter((c) => q.calls.includes(c.id));
  const id = q.id.replace(/\W+/g, "-");
  return (
    <li className={must ? "q must" : "q"}>
      <p className="small"><b className={must ? "tag red" : "tag"}>{must ? "Needed to go live" : "Can wait"}</b> Ask the <b>{q.owner.toLowerCase()}</b>, who usually answers in {plural(q.wait, "working day")}.</p>
      <p className="ask">{q.text}</p>
      {q.kind === "rule" && (
        <div className="row">
          <button disabled={busy} onClick={() => onAnswer({ who: "staff" })}>Staff are right: change the sheet</button>
          <button disabled={busy} className="quiet" onClick={() => onAnswer({ who: "sheet" })}>The sheet is right: staff booked wrongly</button>
        </div>
      )}
      {q.kind === "term" && (
        <>
          <label htmlFor={id}>Visit type</label>
          <select id={id} value={value} onChange={(e) => setValue(e.target.value)}>
            {q.options.map((o) => <option key={o.value} value={o.value}>{o.value} (fits {o.explains} of {q.calls.length} bookings)</option>)}
          </select>
          <div className="row">
            <button disabled={busy} onClick={() => onAnswer({ who: "staff", value })}>Add to the word list</button>
            <button disabled={busy} className="quiet" onClick={() => onAnswer({ who: "sheet" })}>Leave these calls to staff</button>
          </div>
        </>
      )}
      {q.kind === "nurse" && (
        <>
          <div className="fields">
            <div>
              <label htmlFor={id}>Phrase that goes to the nurse line</label>
              <input id={id} list={`${id}-l`} maxLength={80} value={value} onChange={(e) => setValue(e.target.value)} />
              <datalist id={`${id}-l`}>{q.options.map((o) => <option key={o.value} value={o.value} />)}</datalist>
            </div>
            <div>
              <label htmlFor={`${id}-s`}>Clinical lead's initials</label>
              <input id={`${id}-s`} maxLength={40} value={sign} onChange={(e) => setSign(e.target.value)} />
            </div>
          </div>
          <ul className="small">
            {q.options.map((o) => <li key={o.value}>"{o.value}" catches {o.explains} of {q.calls.length}{o.extra ? ` and also stops ${plural(o.extra, "ordinary call")}` : " and no ordinary call"}</li>)}
          </ul>
          <p className="small">The phrase works in all clinics. It also stops a caller who says "no {value || "such thing"}".</p>
          <button disabled={busy} onClick={() => onAnswer({ who: "staff", value, sign_off: sign })}>Add the phrase</button>
        </>
      )}
      <details>
        <summary>See the {plural(mine.length, "call")}</summary>
        <ul className="small">{mine.map((c) => <li key={c.id}>Call {c.id}: {c.reason}, age {c.age}, {c.patient}, {c.payer || "no payer"}{c.note && `, "${c.note}"`}. Staff: {c.booked}. Assistant: {c.assistant.join(" or ") || "leaves it to staff"}.</li>)}</ul>
      </details>
    </li>
  );
}
