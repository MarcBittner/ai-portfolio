import { useEffect, useRef, useState } from "react";
import { accept, ACCEPT_DAYS, dueDays, escalate, orderFix, recordCause, status, undecide, whyNotAccept, type Desk } from "./desk";
import { CONTROLS, DAY, plural, type ControlId, type Fact, type Finding } from "./engine";
import { parseTime } from "./records";
import { go } from "./App";
import { dateValue, Tag } from "./parts";

const PAGE = 100;
type Props = { desk: Desk; set: (d: Desk) => void; control: ControlId | null; open: string | null };

export function Findings({ desk, set, control, open }: Props) {
  const now = new Map(desk.controls.flatMap((c) => c.findings).map((f) => [f.key, f]));
  const all = [...now.values(), ...Object.keys(desk.outcomes).map((k) => desk.seen[k])]
    .filter((f) => !control || f.control === control)
    .map((f) => ({ f, s: status(desk, f.key) }))
    .sort((a, b) => Number(b.s.open) - Number(a.s.open) || b.f.score - a.f.score || a.f.key.localeCompare(b.f.key));
  // A decision can move the finding down the list, so it is kept open and in sight.
  const box = useRef<HTMLElement>(null), moved = useRef(false);
  const decided = (key: string) => (d: Desk) => { moved.current = true; set(d); go("controls", control ?? "", key); };
  useEffect(() => { if (moved.current) { moved.current = false; box.current?.scrollIntoView({ block: "nearest" }); } }, [desk]);
  const todo = all.filter((x) => x.s.open).length;
  const shown = open ?? all[0]?.f.key;
  const [limit, setLimit] = useState(PAGE);
  return (
    <section className="findings" id="findings">
      <h2>{control ? CONTROLS[control].name : "Do these first"}: {todo ? `${todo} of ${plural(all.length, "finding")} need work, highest risk on top` : all.length ? `${plural(all.length, "finding")}, none needs work now` : "no findings"}</h2>
      {control && <p><a href="#/controls">Show the findings of all controls</a></p>}
      {all.filter((x, i) => i < limit || x.f.key === open).map(({ f, s }) => {
        const on = shown === f.key;
        return (
          <article key={f.key} ref={on ? box : undefined} className={on ? "on" : ""}>
            <button className="head" aria-expanded={on} onClick={() => go("controls", control ?? "", on ? "-" : f.key)}>
              <span className={`score s${f.score >= 15 ? 3 : f.score > desk.limit ? 2 : 1}`} title={f.why}>{f.score}</span>
              <span className="title">{f.title}<small>{CONTROLS[f.control].name}</small></span>
              <Tag tone={s.tone}>{s.label}</Tag>
            </button>
            {on && <div className="body">
              <div>
                <h3>What the records show{now.has(f.key) ? "" : " in the earlier export"}</h3>
                <ol>{f.facts.map((x, i) => <FactLine key={i} fact={x} desk={desk} live={now.has(f.key)} />)}</ol>
                <p className="why">Risk score {f.score}: {f.why}.</p>
              </div>
              <Decide key={f.key + desk.asOf} f={f} desk={desk} set={decided(f.key)} live={now.has(f.key)} />
            </div>}
          </article>
        );
      })}
      {all.length > limit && <button onClick={() => setLimit(limit + PAGE)}>Show {Math.min(PAGE, all.length - limit)} more of {all.length - limit}</button>}
    </section>
  );
}

function FactLine({ fact, desk, live }: { fact: Fact; desk: Desk; live: boolean }) {
  const [shown, setShown] = useState(false);
  const source = fact.file && fact.line && live;
  return (
    <li>{fact.text} {source && <button className="link small" aria-expanded={shown} onClick={() => setShown(!shown)}>{fact.file}.csv line {fact.line}</button>}
      {source && shown && <code>{desk.texts[fact.file!].split("\n")[fact.line! - 1]}</code>}
    </li>
  );
}

function Decide({ f, desk, set, live }: { f: Finding; desk: Desk; set: (d: Desk) => void; live: boolean }) {
  const [error, setError] = useState("");
  const [until, setUntil] = useState(dateValue(desk.asOf + 30 * DAY));
  const [reason, setReason] = useState("");
  const [cause, setCause] = useState("");
  const s = status(desk, f.key), decision = desk.decisions[f.key], no = whyNotAccept(desk, f);
  const apply = (r: Desk | string) => { if (typeof r === "string") setError(r); else { setError(""); set(r); } };
  const decided = Boolean(decision || desk.causes[f.key]);
  const send = <button className={f.incident ? "main" : ""} onClick={() => apply(escalate(desk, f.key))}>{f.incident ? "Send to counsel" : "Send to leadership"}</button>;
  return (
    <div className="decide">
      <h3>{live ? "Your decision" : "Result"}</h3>
      <p><b>{s.label}.</b> {s.detail}</p>
      {live && <>
        <p><b>Next step:</b> {f.fix}</p>
        {!f.past && !decision && <>
          <div className="row">
            {f.incident ? send : <button className="main" onClick={() => apply(orderFix(desk, f.key))}>Order the fix</button>}
            {!f.incident && send}
          </div>
          <p className="hint">Due in {plural(dueDays(f.score), "day")} at this score. {f.incident ? "This orders the fix too, and puts the question to counsel in the brief." : "Both order the fix. Sending it also puts the question in the leadership brief."}</p>
          {no ? <p className="hint">Accepting is not possible. {no}</p> :
            <form onSubmit={(e) => { e.preventDefault(); apply(accept(desk, f.key, parseTime(until), reason)); }}>
              <label>Accept until<input type="date" value={until} max={dateValue(desk.asOf + ACCEPT_DAYS * DAY)} onChange={(e) => setUntil(e.target.value)} /></label>
              <label>Reason<input value={reason} maxLength={300} onChange={(e) => setReason(e.target.value)} placeholder="Why the risk is bearable until then" /></label>
              <button>Accept the risk</button>
            </form>}
        </>}
        {f.past && f.incident && decision?.type !== "escalate" && <div className="row">{send}</div>}
        {f.past && !desk.causes[f.key] && <form onSubmit={(e) => { e.preventDefault(); apply(recordCause(desk, f.key, cause)); }}>
          <label>Cause<input value={cause} maxLength={300} onChange={(e) => setCause(e.target.value)} placeholder="What let this happen" /></label>
          <button>Record the cause</button>
        </form>}
        {decided && <button className="link" onClick={() => { setError(""); set(undecide(desk, f.key)); }}>Take the decision back</button>}
      </>}
      {error && <p className="error" role="alert">{error}</p>}
    </div>
  );
}
