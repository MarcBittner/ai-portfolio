import { useState } from "react";
import { createRoot } from "react-dom/client";
import {
  GATE, NOTES, OPTIONS, PROBLEMS, SAMPLE_SESSIONS, TICKET, TICKET_OPTION, TICKET_PROBLEM,
  memo, payback, rank, recommend, shipGate, startingFigures, type Note, type Session,
} from "../src/discovery.js";
import type { Sorted } from "../src/sorter.js";
import { Prototype } from "./prototype.js";
import "./style.css";

const problemName = (id: string) => PROBLEMS.find((p) => p.id === id)!.name;

function App() {
  const [figures, setFigures] = useState(startingFigures);
  const [notes, setNotes] = useState<Note[]>(NOTES);
  const [draft, setDraft] = useState("");
  const [sorted, setSorted] = useState<Sorted | { error: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [picked, setPicked] = useState<string | null>(null);
  const [sessions, setSessions] = useState<Session[]>([]);

  const ranked = rank(figures);
  const ticket = ranked.find((p) => p.id === TICKET_PROBLEM)!;
  const best = recommend(figures);
  const option = OPTIONS.find((o) => o.id === picked) ?? best;
  const gate = shipGate(sessions);

  async function sort() {
    setBusy(true);
    setSorted(null);
    try {
      const res = await fetch("/api/sort", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ note: draft }) });
      const data = await res.json();
      setSorted(data);
      if (res.ok && data.problem) setNotes((n) => [...n, { who: "Your interview", level: "End user", quote: draft.trim(), problem: data.problem }]);
    } catch {
      setSorted({ error: "Could not reach the server" });
    }
    setBusy(false);
  }

  const edit = (id: (typeof PROBLEMS)[number]["id"], key: "perWeek" | "minutes", value: string) =>
    setFigures((f) => ({ ...f, [id]: { ...f[id], [key]: Math.max(0, Number(value) || 0) } }));

  return (
    <main>
      <header>
        <p className="kicker">Discovery desk · farm equipment parts distributor (invented)</p>
        <h1>The ticket asks for a chatbot. Is that the problem?</h1>
        <blockquote>{TICKET}</blockquote>
        <p className="verdict">
          Status calls cost <strong>{ticket.hours.toFixed(1)} hours a week</strong>, <strong>{Math.round(ticket.share * 100)}%</strong> of the time
          lost across what the interviews raised. The largest problem is <strong>{ranked[0].name}</strong> at {ranked[0].hours.toFixed(1)} hours.
        </p>
      </header>

      <section>
        <h2>1. What the interviews cost</h2>
        <p>Change any count and the ranking, recommendation and memo follow.</p>
        <table>
          <thead><tr><th>Problem</th><th>Times a week</th><th>Minutes each</th><th>Hours a week</th></tr></thead>
          <tbody>
            {ranked.map((p) => (
              <tr key={p.id} className={p.id === TICKET_PROBLEM ? "ticket" : ""}>
                <td>
                  {p.name}{p.id === TICKET_PROBLEM && <span className="tag">the ticket</span>}
                  <div className="bar"><span style={{ width: `${(p.hours / (ranked[0].hours || 1)) * 100}%` }} /></div>
                </td>
                <td><input aria-label={`${p.name} times a week`} type="number" min="0" value={figures[p.id].perWeek} onChange={(e) => edit(p.id, "perWeek", e.target.value)} /></td>
                <td><input aria-label={`${p.name} minutes each`} type="number" min="0" value={figures[p.id].minutes} onChange={(e) => edit(p.id, "minutes", e.target.value)} /></td>
                <td className="num">{p.hours.toFixed(1)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="note">The VP guessed 200 status calls a week. The counter clerk counted 60. The table starts from the count.</p>
        <details>
          <summary>Interview notes ({notes.length})</summary>
          <ul className="notes">
            {notes.map((n, i) => (
              <li key={i}><b>{n.who}</b> <span className="level">{n.level}</span><br />“{n.quote}” <em>→ {problemName(n.problem)}</em></li>
            ))}
          </ul>
        </details>
        <label htmlFor="note">Add a line from your own interview</label>
        <textarea id="note" maxLength={600} value={draft} onChange={(e) => setDraft(e.target.value)} placeholder="Example: the shelf count said we had four and there were none when I went to pack" />
        <button onClick={sort} disabled={busy || !draft.trim()}>{busy ? "Sorting…" : "Sort this note"}</button>
        {sorted && ("error" in sorted
          ? <p role="alert">{sorted.error}</p>
          : <p className="result" role="status">
              {sorted.problem ? <>Filed under <strong>{problemName(sorted.problem)}</strong> (from: “{sorted.evidence}”).</> : <>No match on the board. That may be a problem nobody has named yet.</>}
              <br /><span className="level">Sorted by: {sorted.source}. {sorted.checked}. The model never changes a count.</span>
            </p>)}
      </section>

      <section>
        <h2>2. Options, and where AI does not belong</h2>
        <div className="options">
          {OPTIONS.map((o) => {
            const p = payback(o, figures);
            return (
              <button key={o.id} className={`option ${o.id === option.id ? "on" : ""}`} aria-pressed={o.id === option.id} onClick={() => setPicked(o.id)}>
                <span className={`ai ${o.ai === "No AI" ? "none" : ""}`}>{o.ai}</span>
                {o.id === best.id && <span className="tag">recommended</span>}
                {o.id === TICKET_OPTION && <span className="tag">the ticket</span>}
                <strong>{o.name}</strong>
                <span>{o.why}</span>
                <span className="num">{o.weeks} weeks to build · {p.saved.toFixed(1)} h/week back · {p.weeks ? `repaid in ${p.weeks} weeks` : "never repaid"}</span>
              </button>
            );
          })}
        </div>
        <p className="note">Hours removed per option are planning guesses, there to be argued with and then tested.</p>
      </section>

      <section>
        <h2>3. The page for the executive</h2>
        <pre aria-label="Memo">{memo(option, figures)}</pre>
      </section>

      <section>
        <h2>4. Prototype, then test it with a real user</h2>
        {option.id === "stock-at-order" ? (
          <>
            <Prototype onDone={(s) => setSessions((all) => [...all, { ...s, tester: `You, try ${all.filter((x) => x.tester.startsWith("You")).length + 1}` }])} />
            <button onClick={() => setSessions((all) => [...SAMPLE_SESSIONS, ...all.filter((s) => s.tester.startsWith("You"))])}>Load 4 earlier sessions</button>
            <table>
              <thead><tr><th>Tester</th><th>Right answer</th><th>Seconds</th></tr></thead>
              <tbody>{sessions.map((s, i) => <tr key={i}><td>{s.tester}</td><td>{s.correct ? "yes" : "no"}</td><td className="num">{s.seconds}</td></tr>)}</tbody>
            </table>
            <p className={`gate ${gate.ship ? "go" : ""}`} role="status">
              {gate.ship ? `Ready to ship: ${Math.round(gate.rate * 100)}% right, median ${gate.median}s.` : `Not yet: ${gate.blockers.join("; ")}.`}
            </p>
            <p className="note">Bar agreed before testing: {GATE.sessions} sessions, {GATE.successRate * 100}% right, median {GATE.medianSeconds} seconds or less.</p>
          </>
        ) : (
          <p>This demo builds a clickable prototype for one option only: <button className="link" onClick={() => setPicked("stock-at-order")}>Show real stock while the order is taken</button>.</p>
        )}
      </section>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
