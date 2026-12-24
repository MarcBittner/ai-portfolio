import { useEffect, useState } from "react";
import type { Overview } from "./types";
import { sayDay } from "./view";

export function Sources({ overview, text, own, onUse, onSample }: {
  overview: Overview; text: string; own: boolean; onUse: (text: string) => void; onSample: () => void;
}) {
  const [draft, setDraft] = useState(text);
  useEffect(() => { setDraft(text); }, [text]);
  return (
    <section className="source-list" aria-label="Sources">
      <h2>Sources {own ? "(yours)" : "(sample)"}</h2>
      <div className="scroll">
        <table>
          <thead><tr><th>Date</th><th>Source</th><th>About</th><th>What it says</th></tr></thead>
          <tbody>{overview.rows.map((r, n) => (
            <tr key={n}><td className="day">{r.date && sayDay(r.date)}</td><td>{r.ref}</td><td>{r.about}</td><td className="says">{r.says}</td></tr>
          ))}</tbody>
        </table>
      </div>
      <details>
        <summary>Edit or paste sources</summary>
        <p>JSON, one document after another: CSAF 2.0 advisories, a known exploited list in the KEV format, STIX 2.1 bundles.</p>
        <textarea className="code" aria-label="Source documents" rows={16} spellCheck={false} value={draft} onChange={(e) => setDraft(e.target.value)} />
        <div className="row">
          <button type="button" className="main" onClick={() => onUse(draft)}>Use these sources</button>
          {own && <button type="button" onClick={onSample}>Back to the sample sources</button>}
        </div>
      </details>
    </section>
  );
}
