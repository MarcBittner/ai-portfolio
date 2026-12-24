import { useEffect, useState } from "react";
import { read } from "./data";
import type { Team } from "./types";

type Props = { base: Team; today: (iso: string) => number; date: (days: number) => string; onChange: (t: Team) => void; onReplace: (t: Team) => void };

/** Keeps what is being typed and passes on only numbers in range. */
function Num({ value, label, min, max, onValue }: { value: number; label: string; min: number; max: number; onValue: (n: number) => void }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const ok = text.trim() !== "" && +text >= min && +text <= max;
  return <input type="number" aria-label={label} aria-invalid={!ok} min={min} max={max} value={text} onBlur={() => !ok && setText(String(value))}
    onChange={(e) => { setText(e.target.value); const n = +e.target.value; if (e.target.value.trim() !== "" && n >= min && n <= max) onValue(n); }} />;
}

export function Editor({ base, today, date, onChange, onReplace }: Props) {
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
          {base.projects.map((p, i) => <tr key={p.id}><td>{p.name}</td><td><input type="date" aria-label={`Promised date of ${p.name}`} value={p.promised === null ? "" : date(p.promised)}
            onChange={(e) => { const v = e.target.value; const n = v ? today(v) : null; if (n === null || (n > 0 && n <= 400)) edit((t) => { t.projects[i].promised = n; }); }} /></td></tr>)}
        </tbody></table></div></details>
      <details><summary>People, support work and leave</summary>
        <div className="scroll"><table><thead><tr><th>Person</th><th>Can do</th><th>Support, % of the day</th><th>Away from working day</th><th>Days away</th></tr></thead><tbody>
          {base.people.map((p, i) => <tr key={p.name}><td>{p.name}</td><td>{Object.keys(p.skills).join(", ")}</td>
            <td>{p.supportSkill ? <Num label={`Support share of ${p.name}`} min={0} max={80} value={Math.round(p.support * 100)} onValue={(n) => edit((t) => { t.people[i].support = n / 100; })} /> : "none"}</td>
            <td><Num label={`First day away of ${p.name}`} min={1} max={400} value={p.awayFrom + 1} onValue={(n) => edit((t) => { t.people[i].awayFrom = Math.round(n) - 1; })} /></td>
            <td><Num label={`Days away of ${p.name}`} min={0} max={200} value={p.awayDays} onValue={(n) => edit((t) => { t.people[i].awayDays = Math.round(n); })} /></td></tr>)}
        </tbody></table></div>
        <p><label>Meetings, % of each day <Num label="Meetings share" min={0} max={80} value={Math.round(base.meetings * 100)} onValue={(n) => edit((t) => { t.meetings = n / 100; })} /></label></p></details>
      <details><summary>Tasks and estimates</summary>
        <div className="scroll"><table><thead><tr><th>Task</th><th>Skill</th><th>Days of work</th><th>Waits for</th></tr></thead><tbody>
          {base.tasks.map((x, i) => <tr key={x.id}><td>{x.title}{x.optional && <small>optional</small>}</td><td>{x.skill}</td>
            <td><Num label={`Days for ${x.title}`} min={0.5} max={200} value={x.days} onValue={(n) => edit((t) => { t.tasks[i].days = n; })} /></td>
            <td>{x.needs.map((n) => base.tasks.find((y) => y.id === n)?.title).join(", ") || "nothing"}</td></tr>)}
        </tbody></table></div></details>
      <details><summary>The {base.history.length} finished tasks the slips come from</summary>
        <div className="scroll"><table><thead><tr><th>Task</th><th>Estimated</th><th>Took</th><th>Slip</th></tr></thead><tbody>
          {base.history.map((h, i) => <tr key={i}><td>{h.title}</td><td>{h.estimate}</td><td>{h.actual}</td><td>× {(h.actual / h.estimate).toFixed(2)}</td></tr>)}
        </tbody></table></div></details>
      <details><summary>Paste your own team as JSON</summary>
        <p>Press <b>Show the current plan as text</b> to see the shape. Nothing you paste leaves this browser.</p>
        <textarea aria-label="Team as JSON" rows={12} spellCheck={false} wrap="off" value={text} onChange={(e) => setText(e.target.value)} />
        {error && <p className="error" role="alert">{error}</p>}
        <div className="row"><button className="primary" onClick={use}>Use this team</button><button onClick={() => { setError(""); setText(JSON.stringify(base, null, 1)); }}>Show the current plan as text</button></div></details>
    </section>
  );
}
