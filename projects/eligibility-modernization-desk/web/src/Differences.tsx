import { useState } from "react";
import type { Difference } from "./api";
import type { Send } from "./App";

function Card({ d, send }: { d: Difference; send: Send }) {
  const [note, setNote] = useState("");
  const path = `/api/differences/${d.area}`;
  return (
    <li className={d.resolved ? "diff done" : "diff"}>
      <h3>{d.title}</h3>
      <p>{d.policy}</p>
      <p>{d.finding}</p>
      {d.resolved ? <p><strong>{d.resolution}</strong></p> : (
        <>
          <p className="muted">{d.affected} affected, for example {d.examples.join(", ")}</p>
          {d.newServiceWrong ? (
            <button type="button" onClick={() => send(path, { fixNewService: true })}>Correct the new service</button>
          ) : (
            <form onSubmit={(e) => { e.preventDefault(); send(path, { fixNewService: false, note }); }}>
              <label>Why the legacy result is wrong
                <input value={note} maxLength={200} onChange={(e) => setNote(e.target.value)} />
              </label>
              <button type="submit">Keep new behaviour</button>
            </form>
          )}
        </>
      )}
    </li>
  );
}

export default function Differences({ items, send }: { items: Difference[]; send: Send }) {
  return (
    <section aria-labelledby="h-diff" className="card">
      <h2 id="h-diff">Differences to resolve</h2>
      <ul className="diffs">{items.map((d) => <Card key={d.area} d={d} send={send} />)}</ul>
    </section>
  );
}
