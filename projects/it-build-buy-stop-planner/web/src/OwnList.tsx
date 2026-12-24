import { useState } from "react";
import { post, Refused } from "./api";
import { SKILLS, toCsv, type Inputs, type Item, type Person, type Skill } from "./plan";

export function OwnList({ inputs, busy: planning, change }: { inputs: Inputs; busy: boolean; change: (part: Partial<Inputs>, what: string, goToAnswer?: boolean) => void }) {
  const [text, setText] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [done, setDone] = useState("");
  const [busy, setBusy] = useState(false);
  const shown = text ?? toCsv(inputs.items);

  const use = async () => {
    setBusy(true);
    setError("");
    setDone("");
    try {
      const items = await post<Item[]>("/api/table", { csv: shown });
      change({ items }, "Your list of requests");
      setText(null);
      setDone(`${items.length} ${items.length === 1 ? "request" : "requests"} in use. The plan above is new.`);
    } catch (e) {
      setError(e instanceof Refused ? e.message : "The table could not be read.");
    }
    setBusy(false);
  };
  const people = (next: Person[], what: string) => change({ people: next }, what, false);
  const edit = (i: number, part: Partial<Person>) => people(inputs.people.map((p, k) => (k === i ? { ...p, ...part } : p)), `Changed ${part.name ?? inputs.people[i].name}`);

  return (
    <details className="own">
      <summary>Use your own team and requests</summary>
      <h3>Your team</h3>
      <div className="scroll">
        <table className="people">
          <thead><tr><th>Person or role</th><th>Skill</th><th>Hours a month</th><th></th></tr></thead>
          <tbody>
            {inputs.people.map((p, i) => (
              <tr key={i}>
                <td><input aria-label={`Name of person ${i + 1}`} maxLength={80} defaultValue={p.name} key={p.name} onBlur={(e) => { const v = e.target.value.trim(); if (v && v !== p.name) edit(i, { name: v }); else e.target.value = p.name; }} /></td>
                <td><select aria-label={`Skill of ${p.name}`} value={p.skill} onChange={(e) => edit(i, { skill: e.target.value as Skill })}>{SKILLS.map((s) => <option key={s}>{s}</option>)}</select></td>
                <td><input aria-label={`Hours of ${p.name}`} type="number" min={0} max={250} defaultValue={p.hours} key={p.hours} onBlur={(e) => { const v = Number(e.target.value); if (e.target.value !== "" && v >= 0 && v <= 250) { if (v !== p.hours) edit(i, { hours: v }); } else e.target.value = String(p.hours); }} /></td>
                <td><button className="quiet" disabled={planning} onClick={() => people(inputs.people.filter((_, k) => k !== i), `Without ${p.name}`)}>Remove</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <button className="quiet" disabled={inputs.people.length >= 60} onClick={() => people([...inputs.people, { name: `Person ${inputs.people.length + 1}`, skill: "systems", hours: 130, leaves_after: null }], "One more person")}>Add a person</button>
      <h3>Daily work before any project</h3>
      <div className="scroll">
        <table className="people">
          <thead><tr><th>Skill</th><th>Hours a month</th><th>and per new hire</th><th>and per employee</th></tr></thead>
          <tbody>
            {SKILLS.map((s) => {
              const load = inputs.load[s] ?? { base: 0, per_hire: 0, per_head: 0 };
              return (
                <tr key={s}><td>{s}</td>
                  {([["base", 5000], ["per_hire", 100], ["per_head", 10]] as const).map(([k, max]) => (
                    <td key={k}><input aria-label={`${s} ${k.replace("_", " ")}`} type="number" min={0} max={max} step="any" defaultValue={load[k]} key={load[k]} onBlur={(e) => {
                      const v = Number(e.target.value);
                      if (e.target.value !== "" && v >= 0 && v <= max) { if (v !== load[k]) change({ load: { ...inputs.load, [s]: { ...load, [k]: v } } }, `Daily ${s} work`, false); } else e.target.value = String(load[k]);
                    }} /></td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="dim">The company has {inputs.headcount.toLocaleString("en-US")} employees today. An hour of staff counts ${inputs.staff_rate}, an hour of IT upkeep ${inputs.it_rate}.</p>
      <h3>Your requests</h3>
      <p>One row for each way to do a request: build, buy or stop. For something that runs today, add a row “today” with what it costs now. Edit the table, paste one from a spreadsheet or choose a CSV file. “Data” means hours of the data team, not files.</p>
      <textarea aria-label="Requests as a table" rows={12} value={shown} onChange={(e) => { setText(e.target.value); setDone(""); }} spellCheck={false} />
      <div className="row">
        <input type="file" aria-label="Choose a CSV file" accept=".csv,.tsv,.txt" onChange={async (e) => { const f = e.target.files?.[0]; if (!f) return; if (f.size > 400_000) setError("The file is too large. The limit is 200,000 characters."); else { setText(await f.text()); setError(""); } }} />
        <button disabled={busy} onClick={use}>Plan with this list</button>
        {text !== null && <button className="quiet" onClick={() => { setText(null); setError(""); }}>Undo my edits</button>}
      </div>
      {error && <p className="bad" role="alert">{error}</p>}
      <p role="status">{done}</p>
    </details>
  );
}
