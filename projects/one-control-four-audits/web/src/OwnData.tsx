import { useState } from "react";
import { Refused, assess, readRegister } from "./api";
import type { Book, Evidence, RegimeId } from "./types";
import { SHORT } from "./words";

const EXAMPLE = "control,system,date,value\nMultifactor sign-in,Build and image farm,2027-01-04,100";

export function OwnData({ book, onChange }: { book: Book; onChange: (b: Book) => void }) {
  const [text, setText] = useState(EXAMPLE);
  const [json, setJson] = useState("");
  const [said, setSaid] = useState<{ where: "csv" | "json"; good: boolean; lines: string[] } | null>(null);
  const [busy, setBusy] = useState(false);
  const setDate = (id: RegimeId, key: "date" | "start", v: string) => { if (v) onChange({ ...book, regimes: book.regimes.map((r) => (r.id === id ? { ...r, [key]: v } : r)) }); };
  const toggle = (system: string, r: RegimeId, on: boolean) => onChange({ ...book, systems: book.systems.map((s) => (s.id === system ? { ...s, scope: on ? [...s.scope, r] : s.scope.filter((x) => x !== r) } : s)) });
  const tell = (where: "csv" | "json", e: unknown) => setSaid({ where, good: false, lines: e instanceof Refused ? e.problems : [(e as Error).message] });

  const read = async (add: boolean) => {
    setBusy(true);
    try {
      const { evidence } = await readRegister(text, book);
      const next: Evidence[] = add ? [...book.evidence, ...evidence] : evidence;
      onChange({ ...book, evidence: next });
      setSaid({ where: "csv", good: true, lines: [`${evidence.length} ${evidence.length === 1 ? "reading" : "readings"} ${add ? "added" : "now make up the whole register"}.`] });
    } catch (e) { tell("csv", e); } finally { setBusy(false); }
  };
  const useBook = async () => {
    let next: Book;
    try { next = JSON.parse(json) as Book; } catch { return setSaid({ where: "json", good: false, lines: ["This is not JSON. Press Show this book to see the form."] }); }
    setBusy(true);
    try { await assess(next); onChange(next); setSaid({ where: "json", good: true, lines: ["The page now works with your book."] }); } catch (e) { tell("json", e); } finally { setBusy(false); }
  };
  const words = (where: "csv" | "json") => said?.where === where && <div role="status" className={said.good ? "yes" : "no"}>{said.lines.map((l) => <p key={l}>{l}</p>)}</div>;

  return (
    <section className="panel">
      <h2>Your own dates, boundaries and evidence</h2>
      <p className="soft">Your book goes to the server to be worked out and is not kept there. This browser tab remembers it.</p>
      <div className="fields">
        <label>Today<input type="date" value={book.as_of} onChange={(e) => e.target.value && onChange({ ...book, as_of: e.target.value })} /></label>
        {book.regimes.map((r) => <label key={r.id}>{r.id === "soc2" ? "SOC 2 period ends" : `${SHORT[r.id]} assessment`}<input type="date" value={r.date} onChange={(e) => setDate(r.id, "date", e.target.value)} /></label>)}
        <label>SOC 2 period starts<input type="date" value={book.regimes.find((r) => r.id === "soc2")?.start ?? ""} onChange={(e) => setDate("soc2", "start", e.target.value)} /></label>
        <label>CMMC points lost on other practices<input type="number" min={0} max={110} value={book.points_lost_elsewhere} onChange={(e) => { const n = e.target.valueAsNumber; if (Number.isInteger(n) && n >= 0 && n <= 110) onChange({ ...book, points_lost_elsewhere: n }); }} /></label>
      </div>
      <h3>Which system is inside which audit</h3>
      <div className="scroll" tabIndex={0} role="region" aria-label="Boundaries, scrolls sideways">
        <table>
          <thead><tr><th>System</th><th>Owner</th>{book.regimes.map((r) => <th key={r.id}>{SHORT[r.id]}</th>)}</tr></thead>
          <tbody>{book.systems.map((s) => (
            <tr key={s.id}><th scope="row">{s.name}</th><td>{s.owner}</td>{book.regimes.map((r) => <td key={r.id}><input type="checkbox" aria-label={`${s.name} is inside ${SHORT[r.id]}`} checked={s.scope.includes(r.id)} disabled={s.core.includes(r.id)} title={s.core.includes(r.id) ? "This audit exists because of this system" : ""} onChange={(e) => toggle(s.id, r.id, e.target.checked)} /></td>)}</tr>
          ))}</tbody>
        </table>
      </div>
      <h3>Paste readings from your register</h3>
      <textarea aria-label="Readings" rows={5} value={text} spellCheck={false} onChange={(e) => setText(e.target.value)} />
      <div className="row"><button className="main" disabled={busy} onClick={() => void read(true)}>Add these readings</button><button disabled={busy} onClick={() => void read(false)}>Replace the whole register</button></div>
      {words("csv")}
      <details>
        <summary>Use your own controls and systems</summary>
        <p className="soft">The whole book as JSON: audits, systems, controls with a limit for each audit, and evidence. Show this one, change it, use it.</p>
        <textarea aria-label="Book as JSON" rows={8} value={json} spellCheck={false} onChange={(e) => setJson(e.target.value)} />
        <div className="row"><button onClick={() => { setJson(JSON.stringify(book, null, 1)); setSaid(null); }}>Show this book</button><button disabled={busy || !json.trim()} onClick={() => void useBook()}>Use my book</button></div>
        {words("json")}
      </details>
    </section>
  );
}
