import { useState } from "react";
import type { Build, Sample } from "./types";
import { STEP_IDS } from "./view";

interface Row { code: string; names: string; cui: boolean }

export default function Settings({ draft, base, sample, prompt, onChange }:
  { draft: Build; base: Build; sample: Sample; prompt: string; onChange: (b: Build) => void }) {
  const [rows, setRows] = useState<Row[]>(draft.offices.map((o) => ({ ...o, names: o.names.join(", ") })));
  const [problem, setProblem] = useState("");
  const edit = (i: number, patch: Partial<Row>) => setRows(rows.map((r, n) => (n === i ? { ...r, ...patch } : r)));

  const apply = () => {
    const offices = rows.map((r) => ({ code: r.code.trim(), cui: r.cui, names: r.names.split(",").map((n) => n.trim()).filter(Boolean) }));
    const names = offices.flatMap((o) => o.names.map((n) => n.toLowerCase().replace(/^the /, "")));
    const codes = offices.map((o) => o.code);
    const twice = names.find((n, i) => names.indexOf(n) !== i) ?? codes.find((c, i) => codes.indexOf(c) !== i);
    if (offices.some((o) => !/^[A-Za-z0-9][A-Za-z0-9/-]{0,11}$/.test(o.code))) return setProblem("Every office needs a code of 1 to 12 letters, digits, / or -.");
    if (!offices.length) return setProblem("Keep at least one office.");
    if (offices.some((o) => o.names.length > 10 || o.names.some((n) => n.length > 120))) return setProblem("At most 10 names for each office, 120 letters each.");
    if (twice) return setProblem(`"${twice}" is in the table twice.`);
    setProblem("");
    onChange({ ...draft, offices });
  };

  return <div>
    <p className="hint">Each change goes into the draft and is run on every memo at once.</p>
    {STEP_IDS.map((step, i) => <fieldset key={step}>
      <legend>Step {i + 1}. {sample.steps[i].name}</legend>
      {sample.settings.filter((s) => s.step === step).map((s) => <label key={s.key} className="setting">
        <span>{s.name}{draft.settings[s.key] !== base.settings[s.key] && <em> changed</em>}</span>
        <select value={draft.settings[s.key]} onChange={(e) => onChange({ ...draft, settings: { ...draft.settings, [s.key]: e.target.value } })}>
          {s.options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
        </select>
      </label>)}
      {step === "read" && <details><summary>Prompt template the live model gets</summary><pre className="paper">{prompt}</pre></details>}
      {step === "route" && <>
        <div className="scroll"><table className="offices">
          <thead><tr><th>Office</th><th>Names it answers to, with commas between</th><th>Cleared for CUI</th><th /></tr></thead>
          <tbody>{rows.map((r, n) => <tr key={n}>
            <td><input aria-label="Office code" size={7} maxLength={12} value={r.code} onChange={(e) => edit(n, { code: e.target.value })} /></td>
            <td><input aria-label={`Names of ${r.code}`} className="wide" maxLength={1300} value={r.names} onChange={(e) => edit(n, { names: e.target.value })} /></td>
            <td><input aria-label={`${r.code} cleared for CUI`} type="checkbox" checked={r.cui} onChange={(e) => edit(n, { cui: e.target.checked })} /></td>
            <td><button onClick={() => setRows(rows.filter((_, k) => k !== n))}>Remove</button></td>
          </tr>)}</tbody>
        </table></div>
        {problem && <p className="error" role="alert">{problem}</p>}
        <div className="row">
          <button className="main" onClick={apply}>Put table in draft</button>
          <button disabled={rows.length >= 40} onClick={() => setRows([...rows, { code: "", names: "", cui: false }])}>Add office</button>
        </div>
      </>}
    </fieldset>)}
  </div>;
}
