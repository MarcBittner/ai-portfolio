import { useEffect, useRef, useState } from "react";
import { retest } from "./api";
import type { Ask } from "./types";

export function OwnTable({ ask, change }: { ask: Ask; change: (a: Partial<Ask>) => void }) {
  const [text, setText] = useState(ask.table);
  const [kind, setKind] = useState(ask.kind);
  const [note, setNote] = useState<{ bad: boolean; text: string }>();
  const [busy, setBusy] = useState(false);
  const here = useRef(true); // a reset during the test must not be undone when the answer comes
  useEffect(() => { here.current = true; return () => { here.current = false; }; }, []);
  const go = async () => {
    const next: Ask = { ...ask, system: "own", table: text, kind };
    setBusy(true); setNote(undefined);
    try {
      const r = await retest(next);
      if (!here.current) return;
      change({ system: "own", table: text, kind });
      setNote({ bad: false, text: `Read ${r.rows} rows with ${r.fields.length} fields. The findings above are now about a model trained on your table.` });
    } catch (e) {
      setNote({ bad: true, text: (e as Error).message });
    }
    setBusy(false);
  };
  const load = async (f?: File) => {
    if (!f) return;
    if (f.size > 900_000) { setNote({ bad: true, text: "That file is too large. At most 900 KB fit." }); return; }
    setText(await f.text());
  };
  return (
    <details className="own">
      <summary>Test with your own table</summary>
      <p>Paste or open a CSV: a head, 2 to 15 number columns, and the outcome (0 or 1) in the last column. 120 to 3,000 rows. Half trains the model, half stays unseen. The table stays in this browser tab until you reset or close it, and the server does not keep it.</p>
      <input type="file" accept=".csv,.tsv,.txt" aria-label="Open a CSV file" onChange={(e) => void load(e.target.files?.[0])} />
      <textarea rows={8} wrap="off" spellCheck={false} aria-label="Table" placeholder={"income,debt,years,outcome\n41,0.31,4,1\n…"} value={text} onChange={(e) => setText(e.target.value)} />
      <div className="row">
        <label>Train a <select value={kind} onChange={(e) => setKind(e.target.value as Ask["kind"])}><option value="line">logistic model</option><option value="forest">random forest</option></select></label>
        <button disabled={busy} onClick={go}>{busy ? "Testing…" : "Test this table"}</button>
      </div>
      {note && <p role="status" className={note.bad ? "error" : "ok"}>{note.text}</p>}
    </details>
  );
}
