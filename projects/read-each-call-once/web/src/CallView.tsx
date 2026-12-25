import { useEffect, useRef } from "react";
import { Answer, Desk, inWords, Judged, label, Line, Read, sayAnswer } from "./lib";

export type Own = { lines: Line[]; read: Read; why: string; answers: Record<string, Answer> };
type Props = { desk: Desk; view: Judged | null; chosen: number | "own"; own: Own | null; on: string[]; onChoose: (id: number | "own") => void };

export default function CallView({ desk, view, chosen, own, on, onChoose }: Props) {
  const strip = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const box = strip.current, at = box?.querySelector<HTMLElement>('[aria-pressed="true"]');
    if (box && at) box.scrollLeft = at.offsetLeft - box.offsetLeft - 60;
  }, [chosen]);
  const mine = chosen === "own" ? own : null;
  const call = desk.calls.find((c) => c.id === chosen) ?? desk.calls[0];
  const lines = mine ? mine.lines : call.lines;
  const read = mine ? mine.read : view?.reads[call.id];
  const facts = Object.entries(read?.facts ?? {});
  const unsure = facts.filter(([, f]) => f.value === null);
  const booked = desk.teams.filter((t) => t.word);
  return (
    <>
      <div className="strip" ref={strip} role="group" aria-label="Pick a call">
        {desk.calls.map((c) => <button key={c.id} aria-pressed={!mine && c.id === call.id} className={desk.apart.includes(c.id) ? "apart" : ""} aria-label={`Call ${c.id}, ${c.title}${desk.apart.includes(c.id) ? ", teams disagree" : ""}`} onClick={() => onChoose(c.id)}>{c.id}{desk.apart.includes(c.id) && <i>≠</i>}</button>)}
        {own && <button aria-pressed={!!mine} onClick={() => onChoose("own")}>Yours</button>}
      </div>
      <p className="dim">≠ marks the {desk.apart.length} of {desk.calls.length} calls where {booked.length} teams answer “booked?” and do not agree today.</p>
      <div className="two">
        <section className="call">
          <h2>{mine ? "Your call" : `Call ${call.id}: ${call.title}`}</h2>
          <ol>{lines.map((l, i) => {
            const tags = facts.filter(([, f]) => f.line === i);
            return <li key={i} className={tags.length ? "said" : ""}><b>{l.who === "agent" ? "Agent" : "Caller"}</b><span>{l.text} {tags.map(([n, f]) => <em key={n} className={f.value === null ? "unsure" : ""}>{label(n)}{f.value === null ? "?" : ""}</em>)}</span></li>;
          })}</ol>
          {read && <p className="dim">{mine ? mine.why : read.by === "model" ? "Read by the connected model. Code checked every quote." : "Read by the listed phrases, no model."}{facts.every(([, f]) => f.value === false) && " None of the seven facts is in it."}</p>}
          {unsure.map(([n, f]) => <p key={n} className="flag"><b>{label(n)}:</b> unsure. {f.note}</p>)}
        </section>
        <section className="answers">
          <h2>{read ? "One read, and each team’s own meaning" : "What each team’s feature says about it today"}</h2>
          <ul>{desk.teams.map((t) => {
            const today = mine ? undefined : t.own?.answers[call.id];
            const row = view?.rows.find((r) => r.id === t.id);
            const now: Answer | undefined = mine ? mine.answers[t.id] : row?.shared.answers[call.id];
            // A team that is not on the shared read still gets its answer from its own prompt.
            const apart = !mine && !!read && !t.feature && (t.live || (!desk.draft && !on.includes(t.id)));
            const shared = !!read && !apart;
            const shown = shared ? now : today;
            const ownWrong = !mine && !!t.own?.wrong.includes(call.id);
            const bad = shared && !mine && !!row?.shared.wrong.includes(call.id);
            if (!read && t.feature) return null;
            return <li key={t.id}>
              <div><b>{t.name}</b><small>{t.feature ? "New feature" : t.asks}</small></div>
              <strong className={shown === null ? "unsure" : shown ? "yes" : "no"}>{sayAnswer(shown)}</strong>
              <div>{shown === null ? "A person decides" : shown ? t.yes : t.no}
                {shared && <small>{inWords(t.rule)}</small>}
                {bad && <small className="bad">✕ Wrong, the known answer is {sayAnswer(!now)}</small>}
                {apart && <small>{t.live ? "Its own prompt, during the call" : "Not moved yet, its own prompt"}{ownWrong && <span className="bad">, misread</span>}</small>}
                {mine && t.live && <small>In use it reads during the call, with its own prompt</small>}
                {shared && ownWrong && <small className={bad ? "bad" : "good"}>{bad ? "Its own prompt gets it wrong too" : `Its own prompt misread this as ${sayAnswer(today)}`}</small>}
              </div>
            </li>;
          })}</ul>
        </section>
      </div>
    </>
  );
}
