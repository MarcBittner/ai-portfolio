import { useCallback, useEffect, useState } from "react";
import { gql } from "./api.js";
import { Badge, NURSES, time } from "./shared.js";

interface Item {
  id: number;
  createdAt: string;
  temperature: number;
  level: string;
  reasons: string[];
  dueAt: string | null;
  overdue: boolean;
  patient: { id: string; name: string; treatment: string; clinic: string };
}

const QUERY = `query($actor: ID!) { worklist(actor: $actor) { hidden rows {
  id createdAt temperature level reasons dueAt overdue patient { id name treatment clinic } } } }`;

export function Worklist() {
  const [nurse, setNurse] = useState("nurse-us");
  const [data, setData] = useState<{ rows: Item[]; hidden: number }>();
  const [notes, setNotes] = useState<Record<number, string>>({});
  const [message, setMessage] = useState("");

  const load = useCallback(() => {
    gql<{ rows: Item[]; hidden: number }>(QUERY, { actor: nurse }).then(setData, (e: Error) => setMessage(e.message));
  }, [nurse]);
  useEffect(load, [load]);

  const review = (id: number) =>
    gql("mutation($actor: ID!, $id: Int!, $note: String!) { review(actor: $actor, checkin: $id, note: $note) }", { actor: nurse, id, note: notes[id] ?? "" }).then(
      () => {
        setMessage(`Check-in #${id} closed and logged.`);
        load();
      },
      (e: Error) => setMessage(e.message),
    );

  return (
    <section>
      <div className="row">
        <label>
          Signed in as
          <select value={nurse} onChange={(e) => { setNurse(e.target.value); setMessage(""); }}>
            {NURSES.map((n) => <option key={n.id} value={n.id}>{n.label}</option>)}
          </select>
        </label>
        {data && <p className="small">{data.rows.length} waiting. {data.hidden} patients of other clinics are not listed.</p>}
      </div>
      {message && <p className="note">{message}</p>}
      {data?.rows.map((r) => (
        <article key={r.id} className={`card ${r.level}`}>
          <div className="row spread">
            <h3><Badge level={r.level} /> {r.patient.name}</h3>
            <span className={r.overdue ? "late" : "small"}>
              {r.overdue ? "Overdue since " : r.dueAt ? "Review by " : "No deadline"}
              {r.dueAt && time(r.dueAt)}
            </span>
          </div>
          <p className="small">{r.patient.treatment}. Sent {time(r.createdAt)}, temperature {r.temperature.toFixed(1)} C.</p>
          <ul>{r.reasons.map((x) => <li key={x}>{x}</li>)}</ul>
          <div className="row">
            <input aria-label={`Note for check-in ${r.id}`} maxLength={300} placeholder={r.level === "red" ? "What was done? (required)" : "Note (optional)"}
              value={notes[r.id] ?? ""} onChange={(e) => setNotes({ ...notes, [r.id]: e.target.value })} />
            <button onClick={() => review(r.id)}>Mark reviewed</button>
          </div>
        </article>
      ))}
      {data && data.rows.length === 0 && <p>Nothing waiting.</p>}
    </section>
  );
}
