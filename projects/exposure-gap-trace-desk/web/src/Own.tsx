import { useState } from "react";
import type { Files, Problem } from "./api";
import { FILES } from "./text";

export function Own({ files, problem, busy, onTrace, onClose }: { files: Files; problem: Problem | null; busy: boolean; onTrace: (f: Files) => void; onClose: () => void }) {
  const [draft, setDraft] = useState(files);
  return (
    <section className="own" aria-labelledby="own-title">
      <h2 id="own-title">Use your own files</h2>
      <p>Change a line or open a file. The server reads the files for each trace and keeps none of them. Do not put real personal data in here.</p>
      {FILES.map(([name, what]) => (
        <details key={name} open={problem?.file === name || undefined}>
          <summary><b>{name}</b> {what}</summary>
          {problem?.file === name && <p className="bad">{problem.line ? `Line ${problem.line}: ` : ""}{problem.message}</p>}
          <textarea aria-label={name} rows={10} spellCheck={false} value={draft[name] ?? ""} onChange={(e) => setDraft({ ...draft, [name]: e.target.value })} />
          <input type="file" aria-label={`Open a file as ${name}`} onChange={async (e) => {
            const file = e.target.files?.[0];
            if (file) { const text = await file.text(); setDraft((d) => ({ ...d, [name]: text })); }
          }} />
        </details>
      ))}
      <div className="row">
        <button className="go" disabled={busy} onClick={() => onTrace(draft)}>Trace these files</button>
        <button onClick={onClose}>Close</button>
      </div>
    </section>
  );
}
