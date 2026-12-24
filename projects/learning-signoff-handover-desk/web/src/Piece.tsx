import { useState } from "react";
import { call, messages } from "./api";
import { Findings, Marked } from "./Findings";
import type { Result, Row, Sample } from "./types";
import { keptFlags, undecided, type Verdicts } from "./view";

/** A blind second read: the lead's flags stay out of sight until yours are recorded. */
export function Piece({ row, text, sample, critical, onRecord, onClose }: {
  row: Row; text?: string; sample: Sample; critical: string[]; onRecord: (flags: string[]) => Promise<void>; onClose: () => void;
}) {
  const [draft, setDraft] = useState(text ?? "");
  const [result, setResult] = useState<Result>();
  const [verdicts, setVerdicts] = useState<Verdicts>({});
  const [own, setOwn] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string[]>([]);

  const here = Object.entries(sample.standard).filter(([, c]) => c.stages.includes(row.stage));
  const open = result ? undecided(result.findings, verdicts) : 0;
  const flags = keptFlags(result?.findings ?? [], verdicts, own);

  async function run(job: () => Promise<void>) {
    setBusy(true);
    setError([]);
    try { await job(); } catch (e) { setError(messages(e)); }
    setBusy(false);
  }

  return (
    <section className="panel" id="work" aria-label={`Second read of ${row.work_id}`}>
      <div className="row between">
        <h2>Second read: {row.title || row.work_id}</h2>
        <button className="quiet" onClick={onClose}>Close</button>
      </div>
      <p className="muted">{row.work_id} · {row.group} · {sample.stages[row.stage]}. The lead has {row.lead_flags ? "read it too. Their notes stay hidden until yours are recorded." : "not read it yet, so your read cannot be compared or recorded."}</p>
      <div className="split">
        <div>
          {text || result ? <Marked text={draft} result={result} /> : (
            <textarea rows={12} value={draft} onChange={(e) => setDraft(e.target.value)} aria-label="Paste the text of the piece"
              placeholder="The log holds no text for this piece. Paste it here to have it read, or read it where it lives and tick what you found." />
          )}
          <div className="row">
            <button disabled={busy || !draft.trim() || !!result} onClick={() => run(async () => {
              setResult(await call<Result>("/api/read", { text: draft, stage: row.stage }));
            })}>{busy && !result ? "Reading…" : "Read this piece"}</button>
            {result && !text && <button className="quiet" onClick={() => { setResult(undefined); setVerdicts({}); }}>Change the text</button>}
          </div>
        </div>
        <div>
          {result ? <Findings result={result} standard={sample.standard} critical={critical} verdicts={verdicts}
            onVerdict={(i, keep) => setVerdicts({ ...verdicts, [i]: keep })} />
            : <p className="muted">Press <b>Read this piece</b> for a list of findings, each with the sentence it is about. You keep or drop each one.</p>}
          <details>
            <summary>Add a flaw you found yourself</summary>
            {here.map(([k, c]) => (
              <label key={k} className="check">
                <input type="checkbox" checked={own.includes(k)}
                  onChange={(e) => setOwn(e.target.checked ? [...own, k] : own.filter((x) => x !== k))} />
                <span><b>{c.name}.</b> Should be: {c.looks_for}</span>
              </label>
            ))}
          </details>
          {row.lead_flags && <>
            <button disabled={busy || open > 0} onClick={() => run(() => onRecord(flags))}>Record my read</button>{" "}
            <span className="muted">{open > 0 ? `Keep or drop ${open} more finding(s) first.`
              : flags.length ? `Records ${flags.length} flaw(s): ${flags.map((f) => sample.standard[f].name.toLowerCase()).join(", ")}.`
              : "Records the piece as sound."}</span>
          </>}
        </div>
      </div>
      {error.length > 0 && <p role="alert">{error.join(" ")}</p>}
    </section>
  );
}
