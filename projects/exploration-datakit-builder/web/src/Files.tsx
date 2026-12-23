import { useState } from "react";
import { call } from "./api";
import type { Held, SourceFile, State } from "./types";

interface Props { files: SourceFile[]; update: (s: State) => void; run: (path: string, body?: unknown) => void }

function HeldRow({ row, update }: { row: Held; update: (s: State) => void }) {
  const [values, setValues] = useState(row.raw);
  const [error, setError] = useState("");
  const apply = () =>
    call<State>(`/api/held/${row.id}/fix`, { values }).then(update).catch((e: Error) => setError(e.message));
  return (
    <li>
      <p><b>Row {row.row}:</b> {row.reason}</p>
      <div className="fields">
        {Object.entries(values).map(([k, v]) => (
          <label key={k}>{k}
            <input value={v} onChange={(e) => setValues({ ...values, [k]: e.target.value })} />
          </label>
        ))}
        <button onClick={apply}>Apply fix</button>
      </div>
      {error && <p className="error">{error}</p>}
    </li>
  );
}

export default function Files({ files, update, run }: Props) {
  return (
    <>
      {files.map((f) => (
        <section className="card" key={f.slug}>
          <div className="line spread">
            <h2>{f.name} <small>{f.sender}</small></h2>
            {f.loaded
              ? <span className="status">{f.accepted} of {f.rows_in} rows loaded, {f.held.length} held</span>
              : <button className="primary" onClick={() => run(`/api/files/${f.slug}/load`, {})}>Load file</button>}
          </div>
          <pre>{f.preview.join("\n")}</pre>
          {f.loaded && (
            <div className="scroll">
              <table>
                <thead><tr><th>Column in the file</th><th>Stored as</th><th>Conversion</th></tr></thead>
                <tbody>
                  {f.mapping.map((m) => (
                    <tr key={m.source}><td>{m.source}</td><td>{m.target || "not used"}</td><td>{m.change || "none"}</td></tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {f.held.length > 0 && (
            <>
              <h3>Held for a person</h3>
              <ul className="held">{f.held.map((r) => <HeldRow key={`${r.id}-${r.reason}`} row={r} update={update} />)}</ul>
            </>
          )}
        </section>
      ))}
    </>
  );
}
