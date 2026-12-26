import { useState } from "react";
import { usePost, type DeskData, type Row } from "./api";
import type { Shared } from "./main";
import { day, daysLeft, validDay, weekday } from "./store";

const DECIDED = { callback: "You: call back", lawyer: "You: to a lawyer", keep: "You: keep turned down" };

function NumberBox({ label, value, low, high, set }: { label: string; value: number; low: number; high: number; set: (n: number) => void }) {
  const [text, setText] = useState(String(value));
  const ok = /^\d+$/.test(text) && +text >= low && +text <= high;
  return (
    <label>{label}
      <input inputMode="numeric" value={text} aria-invalid={!ok} onChange={(e) => {
        const t = e.target.value.trim();
        setText(t);
        if (/^\d+$/.test(t) && +t >= low && +t <= high) set(+t);
      }} />
      {!ok && <small className="bad">A whole number from {low} to {high}</small>}
    </label>
  );
}

function names(rows: Row[]) {
  const n = rows.map((r) => r.caller);
  return n.length < 2 ? n.join("") : `${n.slice(0, -1).join(", ")} and ${n[n.length - 1]}`;
}

export function Desk({ state, change }: Shared) {
  const { data, error } = usePost<DeskData>("/api/desk", {
    as_of: state.asOf, per_day: state.perDay, prep_days: state.prep,
    answers: state.answers, readings: state.readings, decisions: state.decisions });
  const [when, setWhen] = useState(state.asOf);
  if (!data) return <p className="wait">{error ? `${error} Press "Reset sample data" to start over.` : "Reading today's calls."}</p>;

  const again = data.rows.filter((r) => r.verdict === "callback" || r.verdict === "ask");
  const lawyer = data.rows.filter((r) => r.verdict === "lawyer");
  const stands = data.rows.filter((r) => r.verdict === "declined");
  const slot = Object.fromEntries(data.plan.slots.map((s) => [s.id, s]));
  const planned = data.plan.slots.length;
  const late = data.rows.filter((r) => slot[r.id]?.late);
  const lost = data.rows.filter((r) => slot[r.id]?.lost);
  const first = again.find((r) => !r.decision) ?? again[0];

  return (
    <>
      <section className="hero">
        <div>
          <p className="for">For the intake lead at an injury law office</p>
          <h1>Intake turned away {data.counts.calls} callers. {again.length} should hear from you again.</h1>
          <p>Every turned-down call is read again and checked against the state's filing deadline.
            {again.length > 0 && " The callers who may run out of time come first."}</p>
        </div>
        {first && <a className="button" href={`#/call/${first.id}`}>Open the most urgent call</a>}
      </section>

      <section className="plan">
        <div className="knobs">
          <label>Count days from
            <input type="date" value={when} min="2000-01-01" max="2099-12-31" onChange={(e) => {
              setWhen(e.target.value);
              if (validDay(e.target.value)) change((s) => ({ ...s, asOf: e.target.value }));
            }} />
            {!validDay(when) && <small className="bad">Pick a full date</small>}
          </label>
          <NumberBox label="Call backs per day" value={state.perDay} low={1} high={50} set={(n) => change((s) => ({ ...s, perDay: n }))} />
          <NumberBox label="Days a lawyer needs before a deadline" value={state.prep} low={0} high={60}
            set={(n) => change((s) => ({ ...s, prep: n }))} />
        </div>
        <p className={late.length ? "says bad" : "says"} role="status">
          {error ? error : planned === 0 ? "No call backs are waiting."
            : late.length === 0 ? <><b>At {state.perDay} a day, all {planned} are reached in time.</b> The least that works is {data.plan.needed} a day.</>
            : <><b>At {state.perDay} a day, {names(late)} {late.length === 1 ? "is" : "are"} called too late</b> for a lawyer to have {state.prep} days.
              {lost.length > 0 && ` For ${names(lost)} the deadline itself is gone by then.`} You need {data.plan.needed} a day.</>}
        </p>
      </section>

      <Group title="Call again" note="The turn-down does not hold, or one question decides it." rows={again} slot={slot} />
      <Group title="A lawyer reads these" note="Outside the rules this check knows. It does not guess." rows={lawyer} slot={slot} />
      <Group title="Turn-down stands" note="Every way to read the call ends the same." rows={stands} slot={slot} />
    </>
  );
}

function Group({ title, note, rows, slot }: { title: string; note: string; rows: Row[]; slot: Record<string, DeskData["plan"]["slots"][number]> }) {
  if (!rows.length) return null;
  return (
    <section>
      <h2>{title} <span>{rows.length}</span></h2>
      <p className="note">{note}</p>
      <ul className="rows">
        {rows.map((r) => (
          <li key={r.id} className={r.verdict}>
            <a href={`#/call/${r.id}`}>
              <div className="who"><b>{r.caller}</b><small>Intake: {r.reason}</small></div>
              <div className="what">
                <p className="rep">"{r.rep_note}"</p>
                <p>{r.verdict === "ask" && r.ask ? <><b>Ask first: {r.ask.question}</b> </> : null}{r.why}</p>
              </div>
              <div className="due">
                {r.due && <>
                  <b>{r.days_left === 0 ? "Today" : daysLeft(r.days_left!)}</b>
                  <small>{r.due_now ? "may already be running out" : r.verdict === "ask" ? `could end ${day(r.due)}` : `ends ${day(r.due)}`}</small></>}
                {r.decision ? <small className="chip">{DECIDED[r.decision]}</small> : null}
                {slot[r.id] && <small className={slot[r.id].late ? "chip late" : "chip"}>Call {weekday(slot[r.id].day)}{slot[r.id].late ? ", too late" : ""}</small>}
              </div>
            </a>
          </li>))}
      </ul>
    </section>
  );
}
