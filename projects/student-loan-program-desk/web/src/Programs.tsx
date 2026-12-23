import { useState } from "react";
import { label, money, post, type Program, type State } from "./api";
import type { Run } from "./main";

type Change = { ref: string; applicant: string; before: string; before_amount: number; after: string; after_amount: number };

export function Programs({ state, run }: { state: State; run: Run }) {
  const [code, setCode] = useState(state.programs[0].code);
  const program = state.programs.find((p) => p.code === code)!;
  return (
    <section>
      <h2>Program settings</h2>
      <label>Program
        <select value={code} onChange={(e) => setCode(e.target.value)}>
          {state.programs.map((p) => <option key={p.code} value={p.code}>{p.name}, {p.school}</option>)}
        </select>
      </label>
      <Editor key={`${program.code}-${program.version}`} program={program} run={run} />
    </section>
  );
}

function Editor({ program, run }: { program: Program; run: Run }) {
  const s = program.settings;
  const [form, setForm] = useState({
    min_score: String(s.min_score), max_dti: String(s.max_dti), annual_limit: String(s.annual_limit / 100),
    rate: String(s.rate_bps / 100), fee: String(s.fee_bps / 100), states: s.states.join(", "),
  });
  const [note, setNote] = useState("");
  const [changes, setChanges] = useState<Change[] | null>(null);
  const body = () => ({
    min_score: Number(form.min_score), max_dti: Number(form.max_dti),
    annual_limit: Math.round(Number(form.annual_limit) * 100), rate_bps: Math.round(Number(form.rate) * 100),
    fee_bps: Math.round(Number(form.fee) * 100), states: form.states.split(","),
  });
  const field = (key: keyof typeof form, text: string) => (
    <label>{text}
      <input value={form[key]} onChange={(e) => { setForm({ ...form, [key]: e.target.value }); setChanges(null); }} />
    </label>
  );
  const url = `/api/programs/${program.code}`;
  return (
    <>
      <p>Version {program.version} is live. Each decision records the version it was made under.</p>
      <div className="grid">
        {field("min_score", "Minimum credit score")}
        {field("max_dti", "Maximum debt to income, %")}
        {field("annual_limit", "Annual limit, $")}
        {field("rate", "Interest rate, %")}
        {field("fee", "Origination fee, %")}
        {field("states", "Licensed states")}
      </div>
      <button onClick={() => run(async () => { setChanges((await post<{ changes: Change[] }>(`${url}/preview`, body())).changes); })}>
        Preview impact
      </button>
      {changes && (
        <div className="box">
          <h3>Undecided applications that would change: {changes.length}</h3>
          <div className="scroll">
            <table>
              <thead><tr><th>Applicant</th><th>Today</th><th>With this draft</th></tr></thead>
              <tbody>
                {changes.map((c) => (
                  <tr key={c.ref}><td>{c.applicant}<small>{c.ref}</small></td>
                    <td>{label(c.before)} {money(c.before_amount)}</td>
                    <td>{label(c.after)} {money(c.after_amount)}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
      <div className="box">
        <label>Change note<input value={note} onChange={(e) => setNote(e.target.value)} /></label>
        <button onClick={() => run(async () => {
          const p = await post<Program>(`${url}/publish`, { ...body(), note });
          return `Published version ${p.version}.`;
        })}>Publish new version</button>
      </div>
      <h3>Version history</h3>
      <ul>{program.versions.map((v) => <li key={v.number}>Version {v.number}: {v.note}</li>)}</ul>
    </>
  );
}
