import { useState, type FormEvent } from "react";
import { call } from "./api";
import type { Hit } from "./types";

export default function Notes() {
  const [q, setQ] = useState("where did we see copper minerals in shale");
  const [hits, setHits] = useState<Hit[]>();
  const [error, setError] = useState("");
  const search = (event: FormEvent) => {
    event.preventDefault();
    call<{ hits: Hit[] }>(`/api/notes?q=${encodeURIComponent(q)}`)
      .then((r) => { setHits(r.hits); setError(""); })
      .catch((e: Error) => setError(e.message));
  };
  return (
    <>
      <form className="ask card" onSubmit={search}>
        <label htmlFor="notes">Search the geologists' field notes</label>
        <div className="line">
          <input id="notes" value={q} onChange={(e) => setQ(e.target.value)} />
          <button className="primary">Search notes</button>
        </div>
        <small>Results are the notes themselves, ranked. Nothing is rewritten.</small>
      </form>
      {error && <p className="error" role="alert">{error}</p>}
      {hits?.length === 0 && <p>No note mentions that.</p>}
      {hits?.map((h) => (
        <section className="card" key={`${h.hole_id}-${h.depth_m}`}>
          <h3>{h.hole_id} at {h.depth_m} m <small>{h.prospect}, {h.author}</small></h3>
          <p>{h.text}</p>
          <small>Matched: {h.matched.join(", ")}</small>
        </section>
      ))}
    </>
  );
}
