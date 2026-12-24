import { useState } from "react";
import { clearance, fieldLevel } from "./core/rules";
import { LEVELS, type FieldRow, type Level, type Setup, type SourceRow, type ToolRow } from "./core/types";

const levels = LEVELS.map((l, i) => <option key={l} value={i}>{l}</option>);

function Records({ source, onChange }: { source: SourceRow; onChange(rows: SourceRow["rows"]): void }) {
  const [text, setText] = useState(() => JSON.stringify(source.rows, null, 1));
  const [error, setError] = useState("");
  const save = () => {
    try {
      const rows = JSON.parse(text);
      if (!Array.isArray(rows) || rows.some((r) => !r || typeof r !== "object" || Array.isArray(r))) throw new Error();
      onChange(rows.map((r) => Object.fromEntries(Object.entries(r).map(([k, v]) => [k, String(v)]))));
      setError("");
    } catch {
      setError("This has to be a JSON list of records.");
    }
  };
  return (
    <details>
      <summary>{source.rows.length} sample record{source.rows.length === 1 ? "" : "s"}</summary>
      <textarea rows={8} value={text} onChange={(e) => setText(e.target.value)} aria-label={`Sample records of ${source.node}`} />
      <button onClick={save}>Use these records</button>
      {error && <p className="note bad">{error}</p>}
    </details>
  );
}

export default function Rules({ setup, onChange }: { setup: Setup; onChange(s: Setup): void }) {
  const tool = (key: string, change: Partial<ToolRow>) => onChange({ ...setup, tools: setup.tools.map((t) => (t.key === key ? { ...t, ...change } : t)) });
  const field = (name: string, change: Partial<FieldRow>) => onChange({ ...setup, fields: setup.fields.map((f) => (f.name === name ? { ...f, ...change } : f)) });
  const source = (node: string, change: Partial<SourceRow>) => onChange({ ...setup, sources: setup.sources.map((s) => (s.node === node ? { ...s, ...change } : s)) });
  const names = (chosen: string) => (
    <>
      {!setup.fields.some((f) => f.name === chosen) && <option value={chosen}>choose a field</option>}
      {setup.fields.map((f) => <option key={f.name}>{f.name}</option>)}
    </>
  );

  return (
    <section className="panel" aria-labelledby="rules-title">
      <h2 id="rules-title">The agency's rules</h2>
      <p className="hint">Change any of these and the problems above are worked out again at once. Then press Run the test to see it happen.</p>
      <div className="controls">
        <label>Planned go-live<input type="date" value={setup.goLive} onChange={(e) => e.target.value && onChange({ ...setup, goLive: e.target.value })} /></label>
        <label>Field that names the client<select value={setup.clientField} onChange={(e) => onChange({ ...setup, clientField: e.target.value })}>{names(setup.clientField)}</select></label>
        <label>Field with the client's address<select value={setup.contactField} onChange={(e) => onChange({ ...setup, contactField: e.target.value })}>{names(setup.contactField)}</select></label>
        <label>Agency mail domain<input value={setup.ownDomain} onChange={(e) => onChange({ ...setup, ownDomain: e.target.value.trim().replace(/^@/, "") })} /></label>
      </div>

      <h3>Tools</h3>
      <div className="scroll wide">
        <table>
          <thead><tr><th>Tool</th><th>Agency's own account</th><th>Agreement signed</th><th>Trains on inputs</th><th>Keeps inputs, days</th><th>Who reads what it sends</th><th>May see</th></tr></thead>
          <tbody>
            {setup.tools.map((t) => {
              const c = clearance(t);
              const box = (key: "workspace" | "agreement" | "trains", label: string) => (
                <td><input type="checkbox" aria-label={`${t.name}: ${label}`} checked={t[key]} onChange={(e) => tool(t.key, { [key]: e.target.checked })} /></td>
              );
              return (
                <tr key={t.key}>
                  <th scope="row">{t.name}{t.name !== t.key && <small>{t.key}</small>}</th>
                  {box("workspace", "agency's own account")}
                  {box("agreement", "agreement signed")}
                  {box("trains", "trains on inputs")}
                  <td><input type="number" min={0} max={3650} aria-label={`${t.name}: days it keeps inputs`} value={t.keepsDays} onChange={(e) => tool(t.key, { keepsDays: Math.max(0, Math.round(Number(e.target.value)) || 0) })} /></td>
                  <td>
                    <select aria-label={`${t.name}: who reads what it sends`} value={t.reaches} onChange={(e) => tool(t.key, { reaches: e.target.value as ToolRow["reaches"] })}>
                      <option value="inside">people inside</option>
                      <option value="recipient">whoever it is addressed to</option>
                      <option value="outside">people outside</option>
                    </select>
                  </td>
                  <td><span className={`level l${c.limit}`}>{c.limit === 0 ? "Public only" : `Up to ${LEVELS[c.limit].toLowerCase()}`}</span><small>{c.reason}</small></td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <div className="two">
        <div>
          <h3>Fields on the brief</h3>
          <div className="scroll">
            <table>
              <thead><tr><th>Field</th><th>Level</th><th>Embargo lifts</th></tr></thead>
              <tbody>
                {setup.fields.map((f) => (
                  <tr key={f.name}>
                    <th scope="row">{f.name}</th>
                    <td><select aria-label={`${f.name}: level`} value={f.level} onChange={(e) => field(f.name, { level: Number(e.target.value) as Level })}>{levels}</select></td>
                    <td>{f.level === 3 && <><input type="date" aria-label={`${f.name}: embargo lifts`} value={f.liftsOn ?? ""} onChange={(e) => field(f.name, { liftsOn: e.target.value || undefined })} />{fieldLevel(f, setup.goLive) === 0 && <small>public at go-live</small>}</>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
        <div>
          <h3>Libraries</h3>
          {!setup.sources.length && <p className="hint">This workflow reads from no library.</p>}
          {setup.sources.map((s) => (
            <div key={s.node} className="library">
              <strong>{s.node}</strong>
              <div className="controls">
                <label>Holds work for<select value={s.holds} onChange={(e) => source(s.node, { holds: e.target.value as SourceRow["holds"] })}><option value="all">every client</option><option value="one">this client only</option></select></label>
                <label>Level<select value={s.level} onChange={(e) => source(s.node, { level: Number(e.target.value) as Level })}>{levels}</select></label>
                <label>Client column<input value={s.clientColumn} onChange={(e) => source(s.node, { clientColumn: e.target.value })} /></label>
              </div>
              <Records source={s} onChange={(rows) => source(s.node, { rows })} />
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
