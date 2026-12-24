import { useEffect, useState } from "react";
import { sampleStandards, starter } from "./api";

type Props = { traces: string | null; standards: string | null; onUse: (traces: string | null, standards: string | null) => void };

export function Data({ traces, standards, onUse }: Props) {
  const [text, setText] = useState(standards ?? "");
  const [mine, setMine] = useState(traces);
  const [paste, setPaste] = useState("");
  const [note, setNote] = useState("");
  useEffect(() => {
    let live = true;
    setMine(traces);
    if (standards !== null) setText(standards);
    else sampleStandards().then((t) => live && setText(t)).catch((e) => live && setNote(e.message));
    return () => { live = false; };
  }, [traces, standards]);

  async function take(body: string) {
    try {
      const { standards: first } = await starter(body);
      setMine(body); setText(first);
      setNote("Traces read. Set your promises in the standards below, then press Check with these.");
    } catch (e) { setNote((e as Error).message); }
  }

  return (
    <section id="data">
      <h2>Promises, needs and your own traces</h2>
      <p>The standards file holds what each journey promises, what each step needs and which models are proven. Edit it and check again.
        Traces are OpenTelemetry in OTLP JSON, up to 5 MB. They are used for the answer and not stored.</p>
      <div className="controls">
        <label>Trace file <input type="file" accept=".json,.jsonl,application/json" onChange={async (e) => {
          const f = e.target.files?.[0];
          e.target.value = "";
          if (!f) return;
          if (f.size > 5_000_000) setNote("That file is over 5 MB. Export a shorter period.");
          else await take(await f.text());
        }} /></label>
        <a href="/api/sample/traces" download>Download the sample traces</a>
      </div>
      <details>
        <summary>Paste traces instead</summary>
        <textarea aria-label="OTLP JSON" rows={5} value={paste} onChange={(e) => setPaste(e.target.value)} placeholder='{"resourceSpans": [...]}' />
        <button onClick={() => take(paste)} disabled={!paste.trim()}>Read pasted traces</button>
      </details>
      {note && <p role="status" className="note">{note}</p>}
      <label className="block">Standards file (YAML), for {mine === null ? "the sample traces" : "your traces"}
        <textarea rows={16} spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} />
      </label>
      <button className="primary" onClick={() => { setNote(""); onUse(mine, text); }}>Check with these</button>
    </section>
  );
}
