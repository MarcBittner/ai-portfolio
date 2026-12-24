import { useState, type ReactNode } from "react";
import type { DataPolicy, ToolRow } from "./types";
import { place, tone } from "./view";

export function Detail({ tool, policies, onScript, sampleScript, busy, children }: {
  tool: ToolRow; policies: DataPolicy[]; onScript: (name: string, script: string) => void;
  sampleScript?: () => Promise<string>; busy: boolean; children?: ReactNode;
}) {
  const rules = [...tool.skipped, ...tool.covered];
  const abort = tool.effects.filter((e) => e.kind === "abort");
  const effects = tool.effects.filter((e) => e.kind !== "abort");
  return (
    <>
      <h2 id="detail">{tool.name} <span className={`verdict ${tone(tool.verdict)}`}>{tool.verdict}</span></h2>
      <p>{tool.why}. {tool.table && <span className="muted">Table {tool.table}, {tool.operation}.</span>}</p>

      <section id="unread" className={tool.unread.length ? "panel lost" : "panel"}>
        <h3>Could not read</h3>
        {!tool.unread.length && <p>Nothing. Every rule and script this write reaches was read.</p>}
        {tool.unread.map((u, i) => (
          <div key={i}>
            <p><strong>{u.what}</strong>: {u.why}. {u.line && <span className="muted">{place(u)}</span>}</p>
            {u.code && <pre>{u.code}</pre>}
            {u.why.includes("not in the export") && /^[A-Za-z_$][\w$]*$/.test(u.what) &&
              <Paste name={u.what} onScript={onScript} sampleScript={sampleScript} busy={busy} />}
          </div>
        ))}
      </section>

      <section id="sides" className="panel">
        <h3>Rules on the form</h3>
        {!rules.length && <p>No form rule touches what this tool writes.</p>}
        {rules.length > 0 && (
          <div className="scroll">
            <table className="sides">
              <thead><tr><th>Field</th><th>A person on the form</th><th>The agent through the API</th></tr></thead>
              <tbody>
                {rules.map((s, i) => (
                  <tr key={i} className={s.agent ? "skips" : ""}>
                    <th scope="row">{s.label}</th>
                    <td data-label="A person on the form"><strong>{s.form === "mandatory" ? "Must be filled in" : "Cannot be changed"}</strong>
                      <small>{s.kind}: {s.rule}{s.condition && `. Holds when ${s.condition}`}</small></td>
                    <td data-label="The agent through the API"><strong>{s.agent ? "Rule skipped" : s.server?.startsWith("Not touched") ? "Not touched" : "Held on the server"}</strong>
                      <small>{[s.agent ?? s.server?.replace(/^Not touched: /, ""), ...(s.notes ?? [])].join(". ")}</small></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {tool.limits.map((l) => (
          <p key={l.property}>The form offers a list for <strong>{l.label}</strong> ({l.labels.join(", ")}). The tool takes any text.</p>
        ))}
      </section>

      <section className="panel">
        <h3>Also sets off{tool.sets_off.length ? `: ${tool.sets_off.join(", ")}` : ""}</h3>
        {!effects.length && <p>{tool.unread.length ? "Nothing in the part that could be read." : "Nothing beyond the record itself."}</p>}
        <Lines items={effects} />
        {abort.length > 0 && <><h3>Rules that may refuse the write</h3><Lines items={abort} /></>}
      </section>

      {children}

      {tool.operation !== "read" && (
        <section id="repair" className="panel">
          <h3>The repair</h3>
          <p>1. Data policies for the platform owner to add. They are checked on the server, not only on the form. They are the better fix. Test them on a development instance first.</p>
          {policies.length ? policies.map((p, i) => (
            <div key={i} className="policy">
              <strong>{p.short_description}</strong> on {p.table}<br />
              Condition: <code>{p.conditions}</code><br />
              {p.fields.map((f) => `${f.field}: ${f.mandatory ? "mandatory" : "read-only"}`).join(", ")}
              {p.note && <small>{p.note}.</small>}
            </div>
          )) : <p className="muted">None needed for this tool.</p>}
          <p>2. The tool definition{tool.verdict === "ready" ? "" : ", made stricter"}.</p>
          <pre>{JSON.stringify(tool.definition, null, 2)}</pre>
          <p>3. The entry in the gate file.</p>
          <pre>{JSON.stringify(tool.gate, null, 2)}</pre>
        </section>
      )}
    </>
  );
}

function Lines({ items }: { items: ToolRow["effects"] }) {
  return (
    <ul className="lines">
      {items.map((e, i) => (
        <li key={i}>
          {e.words}
          <small>{place(e)}{e.chain.length > 1 && ` (reached through: ${e.chain.join(" > ")})`}</small>
          {e.code && <pre>{e.code}</pre>}
        </li>
      ))}
    </ul>
  );
}

function Paste({ name, onScript, sampleScript, busy }: {
  name: string; onScript: (name: string, script: string) => void; sampleScript?: () => Promise<string>; busy: boolean;
}) {
  const [text, setText] = useState("");
  const [shown, setShown] = useState("");
  return (
    <div className="paste">
      <label>Paste the script of {name}
        <textarea rows={5} maxLength={100000} value={text} onChange={(e) => setText(e.target.value)} spellCheck={false} />
      </label>
      {shown && <pre>{shown}</pre>}
      <div className="row">
        {sampleScript && !shown && <button className="quiet" onClick={async () => setShown(await sampleScript())}>Show the script</button>}
        {shown && <button className="quiet" onClick={() => setText(shown)}>Use this script</button>}
        <button disabled={busy || !text.trim()} onClick={() => onScript(name, text)}>Check again</button>
      </div>
    </div>
  );
}
