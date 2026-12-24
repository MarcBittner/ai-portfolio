import { useState } from "react";
import type { Sources } from "./types";

const FIELDS: { key: keyof Sources; label: string; hint: string; rows: number }[] = [
  { key: "after", label: "New code", hint: "One Java 21 file, the version the agent wrote. Its helper types can be in the same file.", rows: 16 },
  { key: "tests", label: "Tests", hint: "One JUnit 5 class. @Test and @ParameterizedTest with @CsvSource or @ValueSource work.", rows: 16 },
  { key: "before", label: "Old code (optional)", hint: "The same file before the change. Only lines that differ are checked.", rows: 8 },
  { key: "ticket", label: "Ticket (optional)", hint: "One rule per line. Used to find the rule that decides a gap.", rows: 8 },
];

export function Editor({ sources, busy, canClose, onClose, onCheck }: {
  sources: Sources; busy: boolean; canClose: boolean; onClose: () => void; onCheck: (s: Sources) => void;
}) {
  const [draft, setDraft] = useState(sources);
  return (
    <section className="card">
      <div className="bar">
        <h3>Code to check</h3>
        <button className="main" disabled={busy || !draft.after.trim() || !draft.tests.trim()} onClick={() => onCheck(draft)}>Check these tests</button>
        {canClose && <button onClick={onClose}>Close without changes</button>}
      </div>
      <p><small>Plain Java only: values, strings, numbers, collections, streams, dates and your own classes. Files, network, threads and
        frameworks are refused. Nothing you paste is stored.</small></p>
      <div className="fields">
        {FIELDS.map((f) => (
          <label key={f.key}>
            <b>{f.label}</b> <small>{f.hint}</small>
            <textarea rows={f.rows} spellCheck={false} maxLength={20000} value={draft[f.key]}
              onChange={(e) => setDraft({ ...draft, [f.key]: e.target.value })} />
          </label>
        ))}
      </div>
    </section>
  );
}
