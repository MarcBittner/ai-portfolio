import { useState } from "react";
import type { Note, Replay, Settings, Visit } from "./api";
import { OUTCOME, sortNotes } from "./view";

const place = (v: Visit | null, none: string) => (v ? <>{v.name || `Patient ${v.mrn}`}<br /><small>visit {v.number}, {v.start}</small></> : none);

export function Notes({ data, query, settings }: { data: Replay; query: string; settings: Settings }) {
  const [all, setAll] = useState(false);
  const [open, setOpen] = useState("");
  const list = sortNotes(data.run.notes);
  const first = data.first.outcomes;
  const some = list.filter((n) => n.outcome !== "right" || first[n.id] !== "right");
  const shown = all ? list : some;
  return (
    <section>
      <h2>2. Every note, one by one</h2>
      <div className="tabs">
        <button aria-pressed={!all} onClick={() => setAll(false)}>Went wrong or waited ({some.length})</button>
        <button aria-pressed={all} onClick={() => setAll(true)}>All notes ({list.length})</button>
      </div>
      {!shown.length && <p className="calm">No note went wrong or had to wait.</p>}
      <ul className="notes">
        {shown.map((n) => (
          <li key={n.id}>
            <button className="row" aria-expanded={open === n.id} onClick={() => setOpen(open === n.id ? "" : n.id)}>
              <b>{n.id}</b>
              <span>{n.started} {n.clinician_name || n.clinician}</span>
              <span className={`chip ${n.outcome}`}>{OUTCOME[n.outcome]}</span>
              <span className="why">{first[n.id] !== n.outcome && <em>Day one: {OUTCOME[first[n.id]].toLowerCase()}. </em>}{n.why}</span>
            </button>
            {open === n.id && <Detail n={n} query={query} settings={settings} />}
          </li>
        ))}
      </ul>
    </section>
  );
}

function Detail({ n, query, settings }: { n: Note; query: string; settings: Settings }) {
  const bound = query.replace(/:(\w+)/g, (_, k: string) => (typeof n.params[k] === "number" ? String(n.params[k]) : `'${String(n.params[k]).replace(/'/g, "''")}'`));
  return (
    <div className="detail">
      <div className="facts">
        <div><h4>Belongs on</h4><p>{place(n.belongs, "Not on the visit list")}</p></div>
        <div className={n.outcome}><h4>Landed on</h4><p>{n.outcome === "unchecked" && !n.landed ? "Accepted, place unknown" : place(n.landed, "Nowhere")}</p></div>
        <div><h4>Patient picked in the app</h4><p>{n.picked || "Nobody"}</p></div>
        <div><h4>EHR answer</h4><p>{n.ack || "Not sent"}{n.signed && <><br /><small>The note is signed</small></>}</p></div>
      </div>
      <p>{n.why}</p>
      {n.found.length > 0 && <div className="scroll"><table>
        <thead><tr><th>Visits that fit</th><th>Patient</th><th>Minutes apart</th><th>{settings.visit_field}</th></tr></thead>
        <tbody>{n.found.map((f) => <tr key={f.key}><td>{f.slot}</td><td>{f.name || f.mrn}</td><td>{f.gap}</td><td>{f.number || "empty"}</td></tr>)}</tbody>
      </table></div>}
      {n.fits > n.found.length && <p className="hint">The nearest {n.found.length} of {n.fits} are listed.</p>}
      <details><summary>The SQL that looked for the visit</summary><pre>{bound}</pre></details>
      {n.message && <details><summary>The HL7 message that was sent</summary><pre>{n.message}</pre></details>}
    </div>
  );
}
