import { useState } from "react";
import type { Sources } from "./types";

const FIELDS: { key: keyof Sources; label: string; hint: string; rows: number }[] = [
  { key: "after", label: "New code", hint: "One Java 21 file, the version the agent wrote. Its helper types can be in the same file.", rows: 16 },
  { key: "tests", label: "Tests", hint: "One JUnit 5 class. @Test and @ParameterizedTest with @CsvSource or @ValueSource work. AssertJ and Mockito are not available.", rows: 16 },
  { key: "before", label: "Old code (optional)", hint: "The same file before the change. Only lines that differ are checked.", rows: 8 },
  { key: "ticket", label: "Ticket (optional)", hint: "One rule per line. Used to find the rule that decides a gap.", rows: 8 },
];

export function Editor({ sources, busy, canClose, onClose, onCheck, onDraft }: {
  sources: Sources; busy: boolean; canClose: boolean; onClose: () => void; onCheck: (s: Sources) => void; onDraft: (s: Sources) => void;
}) {
  const [draft, setDraft] = useState(sources);
  const ready = draft.after.trim() !== "" && draft.tests.trim() !== "";
  function change(next: Sources) {
    setDraft(next);
    onDraft(next);
  }
  return (
    <section className="card">
      <div className="bar">
        <h3>Code to check</h3>
        <button className="main" disabled={busy || !ready} onClick={() => onCheck(draft)}>Check these tests</button>
        {canClose && <button onClick={onClose}>Close without changes</button>}
      </div>
      {!ready && <p>Paste the new code and its tests, then press <b>Check these tests</b>.</p>}
      <p><small>Plain Java only: values, strings, numbers, collections, streams, dates and your own classes. Files, network, threads and
        frameworks are refused. The server keeps nothing you paste.</small></p>
      <div className="fields">
        {FIELDS.map((f) => (
          <label key={f.key}>
            <b>{f.label}</b> <small>{f.hint}</small>
            <textarea rows={f.rows} spellCheck={false} maxLength={20000} value={draft[f.key]}
              onChange={(e) => change({ ...draft, [f.key]: e.target.value })} />
          </label>
        ))}
      </div>
    </section>
  );
}
