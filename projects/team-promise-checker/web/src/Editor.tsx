import { useEffect, useState } from "react";
import { dateOf, daysUntil, finish, iso, read, words } from "./data";
import { HORIZON } from "./engine";
import type { Team } from "./types";

type Props = { base: Team; onChange: (t: Team) => void; onReplace: (t: Team) => void };

/** Keeps what is being typed and passes on only numbers in range. */
export function Num({ value, label, min, max, onValue }: { value: number; label: string; min: number; max: number; onValue: (n: number) => void }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const ok = text.trim() !== "" && +text >= min && +text <= max;
  return <><input type="number" aria-label={label} aria-invalid={!ok} min={min} max={max} value={text} onBlur={() => !ok && setText(String(value))}
    onChange={(e) => { setText(e.target.value); const n = +e.target.value; if (e.target.value.trim() !== "" && n >= min && n <= max) onValue(n); }} />{!ok && <small role="alert">({min} to {max})</small>}</>;
}

/** A date can be typed: half a date changes nothing, an emptied field takes the promise away on leaving it. */
function When({ base, i, onChange }: { base: Team; i: number; onChange: (days: number | null) => void }) {
  const p = base.projects[i], value = p.promised === null ? "" : iso(dateOf(base.today, p.promised));
  const [text, setText] = useState(value);
  const [note, setNote] = useState("");
  useEffect(() => setText(value), [value]);
  return <><input type="date" aria-label={`Promised date of ${p.name}`} value={text}
    onChange={(e) => {
      const v = e.target.value, n = v ? daysUntil(base.today, v) : 0;
      setText(v);
      const fits = n > 0 && n < HORIZON;
      setNote(v >= "1000" && !fits ? `Choose a day from ${finish(base.today, 1)} to ${finish(base.today, HORIZON - 1)} ${dateOf(base.today, HORIZON - 1).getUTCFullYear()}.` : "");
      if (fits) onChange(n);
    }}
    onBlur={(e) => { if (!e.target.value && !e.target.validity.badInput) onChange(null); else { e.target.value = value; setText(value); } }} />{note && <small role="alert">{note}</small>}</>;
}

export function Editor({ base, onChange, onReplace }: Props) {
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  const edit = (change: (t: Team) => void) => { const next = structuredClone(base); change(next); onChange(next); };
  function use() {
    const got = read(text);
    if ("error" in got) return setError(got.error);
    setError(""); onReplace(got.team); window.scrollTo({ top: 0 });
  }
  return (
    <section>
      <h2>The plan behind it, or your own</h2>
      <p>Change a number and the page plays the plan again, with your changes from above on top.</p>
      <details><summary>Promised dates</summary>
        <div className="scroll"><table><thead><tr><th>Project, most important first</th><th>Promised for</th></tr></thead><tbody>
          {base.projects.map((p, i) => <tr key={p.id}><td>{p.name}</td><td><When key={base.today} base={base} i={i} onChange={(n) => edit((t) => { t.projects[i].promised = n; })} /></td></tr>)}
        </tbody></table></div></details>
      <details><summary>People, support work and leave</summary>
        <div className="scroll"><table className="cards"><thead><tr><th>Person</th><th>Can do</th><th>Support, % of the day</th><th>First day away, as working day</th><th>Days away</th></tr></thead><tbody>
          {base.people.map((p, i) => <tr key={p.name}><td>{p.name}</td><td data-l="Can do">{Object.entries(p.skills).map(([s, l]) => (l === "learning" ? `${s} (learning)` : s)).join(", ")}</td>
            <td data-l="Support, % of the day">{p.supportSkill ? <Num label={`Support share of ${p.name}`} min={0} max={80} value={Math.round(p.support * 100)} onValue={(n) => edit((t) => { t.people[i].support = n / 100; })} /> : "none"}</td>
            <td data-l="First day away, as working day"><Num label={`First day away of ${p.name}`} min={1} max={400} value={p.awayFrom + 1} onValue={(n) => edit((t) => { t.people[i].awayFrom = Math.round(n) - 1; })} />{p.awayDays > 0 && <small>{words(dateOf(base.today, p.awayFrom + 1))}</small>}</td>
            <td data-l="Days away"><Num label={`Days away of ${p.name}`} min={0} max={200} value={p.awayDays} onValue={(n) => edit((t) => { t.people[i].awayDays = Math.round(n); })} /></td></tr>)}
        </tbody></table></div>
        <p><label>Meetings, % of each day <Num label="Meetings share" min={0} max={80} value={Math.round(base.meetings * 100)} onValue={(n) => edit((t) => { t.meetings = n / 100; })} /></label></p></details>
      <details><summary>Tasks and estimates</summary>
        <div className="scroll"><table className="cards"><thead><tr><th>Task</th><th>Skill</th><th>Days of work</th><th>Waits for</th></tr></thead><tbody>
          {base.tasks.map((x, i) => <tr key={x.id}><td>{x.title}{x.optional && <small>optional</small>}</td><td data-l="Skill">{x.skill}</td>
            <td data-l="Days of work"><Num label={`Days for ${x.title}`} min={0.5} max={200} value={x.days} onValue={(n) => edit((t) => { t.tasks[i].days = n; })} /></td>
            <td data-l="Waits for">{x.needs.map((n) => base.tasks.find((y) => y.id === n)?.title).join(", ") || "nothing"}</td></tr>)}
        </tbody></table></div></details>
      <details><summary>The {base.history.length} finished tasks the slips come from</summary>
        <p>In days of work, like the estimates above. Support, meetings and leave are not in them: the page adds those itself.</p>
        <div className="scroll"><table><thead><tr><th>Task</th><th>Estimated</th><th>Took</th><th>Slip</th></tr></thead><tbody>
          {base.history.map((h, i) => <tr key={i}><td>{h.title}</td><td>{h.estimate}</td><td>{h.actual}</td><td>× {(h.actual / h.estimate).toFixed(2)}</td></tr>)}
        </tbody></table></div></details>
      <details><summary>Paste your own team as JSON</summary>
        <p>Press <b>Show the current plan as text</b> to see the shape. It leaves out the changes you made above. <code>promised</code> and <code>awayFrom</code> count working days from <code>today</code>, <code>support</code> and <code>meetings</code> are shares of a day, and <code>actual</code> is days of work without them. Nothing you paste leaves this browser.</p>
        <textarea aria-label="Team as JSON" placeholder="Paste here" rows={12} spellCheck={false} wrap="off" value={text} onChange={(e) => setText(e.target.value)} />
        {error && <p className="error" role="alert">{error}</p>}
        <div className="row"><button className="primary" onClick={use}>Use this team</button><button onClick={() => { setError(""); setText(JSON.stringify(base, null, 1)); }}>Show the current plan as text</button></div></details>
    </section>
  );
}
