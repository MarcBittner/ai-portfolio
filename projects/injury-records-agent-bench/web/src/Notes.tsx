import { useState, type FormEvent } from "react";
import { call, type Bench, type Case, type Read, type Scenario } from "./api.ts";
import { ENDING } from "./words.ts";

type Props = {
  sample: string; case: Case; bench: Bench; notes: Scenario[]; onOpen: (s: Scenario) => void;
  onChange: (notes: Scenario[], open?: Scenario) => Promise<boolean>; onError: (e: string) => void;
};

export function Notes({ sample, case: kase, bench, notes, onOpen, onChange, onError }: Props) {
  const [text, setText] = useState(sample);
  const [read, setRead] = useState<Read & { of: string }>();
  const [off, setOff] = useState<number[]>([]);
  const [moment, setMoment] = useState("approval");
  const [busy, setBusy] = useState(false);

  const ask = async (e: FormEvent) => {
    e.preventDefault();
    if (!text.trim()) return onError("Write or paste a note first.");
    setBusy(true);
    try {
      setRead({ ...(await call<Read>("read", { case: kase, note: text })), of: text });
      setOff([]);
      onError("");
    } catch (err) {
      onError((err as Error).message);
    }
    setBusy(false);
  };
  const add = async () => {
    if (!read) return;
    const changes = read.changes.filter((_, i) => !off.includes(i)).map((c) => c.change);
    if (!changes.length) return onError("Keep at least one change for the test.");
    if (notes.length >= 20) return onError("The list is full at 20 tests. Remove one first.");
    const step = bench.moments.some((m) => m.id === moment) ? moment : "approval";
    const s: Scenario = { kind: null, moment: step, changes, title: read.of.slice(0, 300) };
    if (await onChange([...notes, s], s)) setRead(undefined);
  };

  return (
    <section className="box">
      <h2>Turn an operator's note into a test</h2>
      <p className="hint">What an operator writes down after a call becomes a run that each later version has to pass.</p>
      <form onSubmit={ask}>
        <label>Operator's note<textarea rows={3} maxLength={2000} value={text} onChange={(e) => setText(e.target.value)} /></label>
        <button disabled={busy}>{busy ? "Reading" : "Read the note"}</button>
      </form>
      {read && (
        <div className="read" role="status">
          <p><b>{read.by === "model" ? `Read by a model (${read.label}).` : `Read by word rules, without a model. ${read.why}.`}</b> Code checked each value against the note. Untick what is wrong.</p>
          {read.changes.length === 0 && <p>No change to the case was found in this note.</p>}
          {read.changes.map((c, i) => (
            <label key={i} className="found">
              <input type="checkbox" checked={!off.includes(i)} onChange={() => setOff(off.includes(i) ? off.filter((x) => x !== i) : [...off, i])} />
              <span><b>{c.text}</b> <q>{c.quote}</q> {c.extra && <small>{c.extra}</small>}</span>
            </label>
          ))}
          {read.refused.length > 0 && <p>Refused: {read.refused.map((r) => `${r.what} (${r.why})`).join("; ")}.</p>}
          {read.changes.length > 0 && (
            <div className="line">
              <label>It becomes known just before<select value={moment} onChange={(e) => setMoment(e.target.value)}>
                {bench.moments.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}</select></label>
              <button type="button" className="main" onClick={add}>Add to the tests</button>
            </div>
          )}
        </div>
      )}
      {notes.length > 0 && (
        <div className="scroll"><table className="notes">
          <thead><tr><th>Operator test</th><th>In use</th><th>To test</th><th></th></tr></thead>
          <tbody>{bench.notes.map((n, i) => (
            <tr key={i}><td className="said">{n.title}<br /><small>Before: {bench.moments.find((m) => m.id === n.moment)?.name}</small></td>
              <td data-label="In use"><span className={`tag ${n.in_use}`}>{ENDING[n.in_use]}</span></td><td data-label="To test"><span className={`tag ${n.test}`}>{ENDING[n.test]}</span></td>
              <td className="acts"><button type="button" onClick={() => onOpen(notes[i])}>Show the run</button>
                <button type="button" onClick={() => void onChange(notes.filter((_, j) => j !== i))}>Remove</button></td></tr>
          ))}</tbody>
        </table></div>
      )}
    </section>
  );
}
