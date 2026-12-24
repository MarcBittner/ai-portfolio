import { useEffect, useRef, useState } from "react";
import { type Files, MAX_BYTES, type Problem } from "./api";
import { FILES } from "./text";

export function Own({ files, problem, busy, onTrace, onClose }: { files: Files; problem: Problem | null; busy: boolean; onTrace: (f: Files) => void; onClose: () => void }) {
  const [draft, setDraft] = useState(files);
  const [tooLarge, setTooLarge] = useState("");
  const box = useRef<HTMLElement>(null);
  // Opens the refused file and brings it into view. It never closes one the reader has opened.
  useEffect(() => {
    const at = problem?.file && box.current?.querySelector<HTMLDetailsElement>(`details[data-file="${CSS.escape(problem.file)}"]`);
    if (at) { at.open = true; at.scrollIntoView({ block: "start" }); }
  }, [problem]);
  return (
    <section ref={box} className="own" aria-labelledby="own-title">
      <h2 id="own-title">Use your own files</h2>
      <p>Change a line or open a file. They run through the same simulated interface. The server reads them for each trace and keeps none of them. Do not put real personal data in here.</p>
      {FILES.map(([name, what]) => (
        <details key={name} data-file={name}>
          <summary><b>{name}</b> {what}</summary>
          {problem?.file === name && <p className="bad">{problem.line ? `Line ${problem.line}: ` : ""}{problem.message}</p>}
          <textarea aria-label={name} rows={10} spellCheck={false} value={draft[name] ?? ""} onChange={(e) => setDraft({ ...draft, [name]: e.target.value })} />
          <input type="file" aria-label={`Open a file as ${name}`} onChange={async (e) => {
            const file = e.target.files?.[0];
            setTooLarge(file && file.size > MAX_BYTES ? name : "");
            if (file && file.size <= MAX_BYTES) { const text = await file.text(); setDraft((d) => ({ ...d, [name]: text })); }
          }} />
          {tooLarge === name && <p className="bad" role="alert">This file is larger than 1.5 MB, so it was not opened.</p>}
        </details>
      ))}
      <div className="row">
        <button className="go" disabled={busy} onClick={() => onTrace(draft)}>Trace these files</button>
        <button onClick={onClose}>Close</button>
      </div>
    </section>
  );
}
