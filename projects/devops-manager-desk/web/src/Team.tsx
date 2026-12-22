import { useState } from "react";
import type { Desk, Draft, Run } from "./types";

export default function Team({ desk, run }: { desk: Desk; run: Run }) {
  const [eid, setEid] = useState("sam");
  const [draft, setDraft] = useState<Draft | null>(null);
  const [text, setText] = useState("");
  const [goal, setGoal] = useState("");
  const [busy, setBusy] = useState(false);
  const person = desk.engineers.find((p) => p.id === eid)!;
  const load = desk.load.find((r) => r.id === eid)!;
  const actions = desk.actions.filter((a) => a.owner === eid);
  const led = desk.incidents.filter((i) => i.lead === eid);
  const saved = desk.one_on_ones.filter((o) => o.engineer === eid);

  const pick = (id: string) => { setEid(id); setDraft(null); setText(""); };

  return (
    <>
      <nav>
        {desk.engineers.map((p) => (
          <button key={p.id} className={p.id === eid ? "" : "quiet"} onClick={() => pick(p.id)}>{p.name}</button>
        ))}
      </nav>
      <section className="panel">
        <h2>{person.name}, {person.level}</h2>
        <div className="grid">
          <div>
            <h3>Record for the last 4 weeks</h3>
            <ul>
              <li>{load.night_pages} night pages of {load.pages} pages</li>
              <li>Incidents led: {led.map((i) => i.id).join(", ") || "none"}</li>
              <li>Actions done: {actions.filter((a) => a.done).length}, open: {actions.filter((a) => !a.done).length}, overdue: {actions.filter((a) => a.overdue).length}</li>
              {actions.filter((a) => !a.done).map((a) => <li key={a.id}>{a.title} {a.overdue && <span className="badge overdue">Overdue</span>}</li>)}
            </ul>
          </div>
          <div>
            <h3>Growth goals</h3>
            <ul>
              {desk.goals.filter((g) => g.engineer === eid).map((g) => (
                <li key={g.id}>
                  <span>{g.title}</span>
                  <label>Progress
                    <select aria-label={`Progress of ${g.title}`} value={g.progress} onChange={(e) => void run(`/api/goals/${g.id}`, "PATCH", { progress: Number(e.target.value) })}>
                      {[...new Set([0, 25, 50, 75, 100, g.progress])].sort((a, b) => a - b).map((v) => <option key={v} value={v}>{v}%</option>)}
                    </select>
                  </label>
                </li>
              ))}
            </ul>
            <form className="row" onSubmit={async (e) => { e.preventDefault(); if (await run("/api/goals", "POST", { engineer: eid, title: goal })) setGoal(""); }}>
              <input aria-label="New growth goal" placeholder="New growth goal" value={goal} minLength={3} required onChange={(e) => setGoal(e.target.value)} />
              <button>Add goal</button>
            </form>
          </div>
        </div>
      </section>
      <section className="panel">
        <h2>1:1 preparation</h2>
        <button disabled={busy} onClick={async () => {
          setBusy(true);
          const d = await run<Draft>(`/api/engineers/${eid}/one-on-one/draft`, "POST");
          setBusy(false);
          if (d) { setDraft(d); setText(d.text); }
        }}>{busy ? "Drafting…" : "Draft 1:1 notes with AI"}</button>
        {draft && (
          <>
            <p><small>Source: {draft.source}. Check: {draft.checked}.</small></p>
            <textarea aria-label="1:1 notes" rows={9} value={text} onChange={(e) => setText(e.target.value)} />
            <button onClick={async () => { if (await run(`/api/engineers/${eid}/one-on-one`, "POST", { text })) { setDraft(null); setText(""); } }}>Save to 1:1 log</button>
          </>
        )}
        {saved.length > 0 && <h3>1:1 log</h3>}
        {saved.map((o, i) => <pre key={i}>{o.text}</pre>)}
      </section>
    </>
  );
}
