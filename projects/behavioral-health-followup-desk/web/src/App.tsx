import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import { Changes } from "./Changes";
import { Visit } from "./Visit";
import type { State } from "./types";
import { statusLabel, usd } from "./view";

export function App() {
  const [state, setState] = useState<State>();
  const [open, setOpen] = useState(1);
  const [error, setError] = useState("");
  const [round, setRound] = useState(0);

  const load = useCallback(() => api<State>("/api/state").then(setState).catch((e) => setError(e.message)), []);
  useEffect(() => void load(), [load]);

  if (!state) return <main><p>{error || "Loading..."}</p></main>;
  const note = state.notes.find((n) => n.id === open) ?? state.notes[0];

  const reset = async () => {
    await api("/api/reset", "POST", {});
    await load();
    setOpen(1);
    setError("");
    setRound(round + 1);
  };

  return (
    <main>
      <header>
        <div>
          <h1>Behavioral health follow-up desk</h1>
          <p>After a care visit, an AI agent drafts the patient's follow-up text. The model never learns who the patient is,
            a clinician approves every message, crisis language goes straight to a person, and a change to the rules ships
            only if it passes the safety cases. All patients and notes are invented.</p>
        </div>
        <button className="quiet" onClick={reset}>Reset sample data</button>
      </header>

      <div className="columns">
        <nav>
          <h2>Today's visits</h2>
          {state.notes.map((n) => (
            <button key={n.id} className={n.id === note.id ? "card on" : "card"} onClick={() => setOpen(n.id)}>
              <strong>{n.title}</strong>
              <span>{n.patient.name}</span>
              <span className={`tag ${state.runs[n.id]?.status === "escalated" ? "stop" : state.runs[n.id]?.status === "approved" ? "ok" : "wait"}`}>
                {statusLabel(state.runs[n.id])}
              </span>
            </button>
          ))}
          <Budget key={state.cap} cap={state.cap} spent={state.spent} onSaved={load} />
        </nav>
        <Visit key={`${note.id}-${round}`} note={note} run={state.runs[note.id]} vendor={state.vendors[0]} reload={load} />
      </div>

      <Changes key={round} proposals={state.proposals} version={state.version} reload={load} />

      <section>
        <h2>Audit log</h2>
        <p className="muted">Who did what. It records no note text and no patient details.</p>
        <div className="scroll">
          <table>
            <thead><tr><th>Who</th><th>Action</th><th>Visit</th></tr></thead>
            <tbody>
              {(state.audit ?? []).map((a, i) => <tr key={i}><td>{a.actor}</td><td>{a.action}</td><td>{a.noteId ?? ""}</td></tr>)}
              {!state.audit?.length && <tr><td colSpan={3}>Nothing yet. Run the agent on a visit.</td></tr>}
            </tbody>
          </table>
        </div>
      </section>
    </main>
  );

}

function Budget({ cap, spent, onSaved }: { cap: number; spent: number; onSaved: () => unknown }) {
  const [value, setValue] = useState(String(cap));
  const [error, setError] = useState("");
  return (
    <form className="budget" onSubmit={async (e) => {
      e.preventDefault();
      try { await api("/api/budget", "PUT", { cap: Number(value) }); await onSaved(); } catch (x) { setError((x as Error).message); }
    }}>
      <label>Daily model budget ($)<input inputMode="decimal" value={value} onChange={(e) => setValue(e.target.value)} /></label>
      <button className="quiet">Save budget</button>
      <p className="muted">Spent today {usd(spent)} of {usd(cap)} (illustrative prices).</p>
      {error && <p className="error">{error}</p>}
    </form>
  );
}
