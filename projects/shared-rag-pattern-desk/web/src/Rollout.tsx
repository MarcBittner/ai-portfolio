import { useEffect, useRef, useState } from "react";
import { writeNote, type Inputs, type Note, type Result, type Team } from "./api";
import { action, hours, plural } from "./words";

export function Rollout({ r, inputs, show }: { r: Result; inputs: Inputs; show: (t: string) => void }) {
  const [team, setTeam] = useState<string | null>(null);
  const [note, setNote] = useState<Note | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState("");
  const turn = useRef(0);
  useEffect(() => { turn.current++; setTeam(null); setNote(null); setError(null); }, [r]);

  const write = async (name: string) => {
    const mine = ++turn.current;
    setTeam(name); setNote(null); setError(null); setCopied("");
    try { const n = await writeNote(inputs, name); if (mine === turn.current) setNote(n); }
    catch (e) { if (mine === turn.current) setError((e as Error).message); }
  };
  const plain = note ? note.text ?? note.lines.map((l) => `${l.label}: ${l.text}`).join("\n\n") : "";
  const copy = async () => {
    try { await navigator.clipboard.writeText(plain); setCopied("Copied"); }
    catch { setCopied("This browser does not allow copying. Select the text instead."); }
  };
  const order = [...r.teams].sort((a, b) => action(a).rank - action(b).rank || b.fixed - a.fixed);
  return (
    <section id="rollout">
      <h2>4. Who moves first, and what to say in the 1:1</h2>
      <p className="hint">The engineers work in product teams, so the hours come out of a product lead's plan. A move should fit in two weeks.</p>
      {r.headline.code !== "go" && <p className="tip">The plan above is not ready. Settle it first: this order and the notes change with it.</p>}
      <ol className="order">{order.map((t) => {
        const a = action(t);
        return (
          <li key={t.team}>
            <div><b>{t.team}: <span className={a.rank > 4 ? "bad" : ""}>{a.title.toLowerCase()}.</span></b> {a.why}<br />{a.rank < 5 && <span>{time(t)}</span>}</div>
            <div className="row">
              {a.rank > 4 && <button onClick={() => show(t.team)}>Show answers</button>}
              <button onClick={() => void write(t.team)} aria-expanded={team === t.team}>Write the 1:1 note</button></div>
            {team === t.team && <div className="note" aria-live="polite">
              {error ? <p className="bad">{error}</p> : !note ? <p>Writing…</p> : <>
                {note.text ? <p className="worded">{note.text}</p>
                  : <dl>{note.lines.map((l) => <div key={l.label}><dt>{l.label}</dt><dd>{l.text}</dd></div>)}</dl>}
                <p className="source">{note.source}</p>
                <button onClick={() => void copy()}>Copy the note</button> <span role="status">{copied}</span></>}
            </div>}
          </li>);
      })}</ol>
    </section>
  );
}

function time(t: Team): string {
  const m = t.move;
  if (!m.hours) return "The move needs no hours.";
  const have = `Needs ${hours(m.hours)}, has ${hours(m.free)} free a week`;
  if (!m.gap) return `${have}: done in ${plural(m.weeks ?? 0, "week")}.`;
  if (m.covers) return `${have}. Ask the product lead to pause “${m.pause}” for two weeks.`;
  return m.pause ? `${have}. Pausing “${m.pause}” is not enough: agree a later start.` : `${have}. All other work has a customer date: agree a later start.`;
}
