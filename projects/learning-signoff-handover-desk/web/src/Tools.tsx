import { useState } from "react";
import { call, download, messages } from "./api";
import { Findings, Marked } from "./Findings";
import type { Result, Row, Sample, Settings, Stage } from "./types";

export function Reader({ sample, critical }: { sample: Sample; critical: string[] }) {
  const example = Object.keys(sample.documents)[1];
  const [text, setText] = useState(sample.documents[example]);
  const [stage, setStage] = useState<Stage>("design");
  const [read, setRead] = useState<{ text: string; result: Result }>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string[]>([]);
  return (
    <section className="panel">
      <h2>Check a document</h2>
      <p>Paste a needs analysis, design document, storyboard or test plan. Change a line and read it again to see a finding go. Nothing here is stored or counted for a lead.</p>
      <label>Stage{" "}
        <select value={stage} onChange={(e) => setStage(e.target.value as Stage)}>
          {Object.entries(sample.stages).map(([k, n]) => <option key={k} value={k}>{n}</option>)}
        </select>
      </label>
      <div className="split">
        <div>
          <textarea rows={20} maxLength={20000} value={text} onChange={(e) => setText(e.target.value)} aria-label="Document text" />
          <div className="row">
            <button disabled={busy || !text.trim()} onClick={async () => {
              setBusy(true);
              setError([]);
              try { setRead({ text, result: await call<Result>("/api/read", { text, stage }) }); } catch (e) { setError(messages(e)); }
              setBusy(false);
            }}>{busy ? "Reading…" : "Read this document"}</button>
            <button className="quiet" onClick={() => { setText(""); setRead(undefined); }}>Clear</button>
          </div>
          <details>
            <summary>How the rules find their way</summary>
            <p>They look for lines that start with Performance gap, Root cause, Sources, Objectives, Practice, Assessment, On-the-job measure, AI use and Checked by. Objectives are numbered O1, sources S1, and an item names its objective: “A1 (O1)”. What they cannot find is listed as not checked, never as passed.</p>
          </details>
        </div>
        <div>
          {read ? <><Findings result={read.result} standard={sample.standard} critical={critical} />
            <details open><summary>Where in the text</summary><Marked text={read.text} result={read.result} /></details></>
            : <p className="muted">Findings appear here.</p>}
          {error.length > 0 && <p role="alert">{error.join(" ")}</p>}
        </div>
      </div>
    </section>
  );
}

export function Log({ sample, rows, settings, onSettings, onImport }: {
  sample: Sample; rows: Row[]; settings: Settings; onSettings: (s: Settings) => void; onImport: (rows: Row[]) => void;
}) {
  const [text, setText] = useState("");
  const [error, setError] = useState<string[]>([]);
  const attempt = async (job: () => Promise<void>) => {
    setError([]);
    try { await job(); } catch (e) { setError(messages(e)); }
  };
  const csv = () => call<string>("/api/export", { rows, settings });
  return (
    <>
      <section className="panel">
        <h2>Your review log</h2>
        <p>One line per piece. Flags are the short names from the standard below, split by a semicolon. Write <code>none</code> when a reader found the piece sound, and leave the field empty when nobody has read it. Status is <code>done</code>, or <code>due</code> for this week. The log stays in this browser tab.</p>
        <div className="row">
          <button className="quiet" onClick={() => attempt(async () => setText(await csv()))}>Show the current log here</button>
          <button className="quiet" onClick={() => attempt(async () => download("review-log.csv", await csv(), "text/csv"))}>Download the log</button>
          <label>Or pick a file <input type="file" accept=".csv,text/csv" onChange={(e) => {
            const file = e.target.files?.[0];
            e.target.value = "";
            if (file) attempt(async () => setText(await file.text()));
          }} /></label>
        </div>
        <textarea rows={12} value={text} onChange={(e) => setText(e.target.value)} aria-label="Review log as CSV" spellCheck={false} className="code"
          placeholder={"work_id,date,group,stage,title,status,lead_flags,second_flags,baseline_days,signoff_days,rework_days\nW-1,2027-03-01,Claims training,design,Late notices,due,none,,15,8,"} />
        <button disabled={!text.trim()} onClick={() => attempt(async () => onImport((await call<{ rows: Row[] }>("/api/import", { csv: text })).rows))}>Use this log</button>
        {error.length > 0 && <div role="alert"><b>The log was not loaded. Nothing changed.</b><ul>{error.map((e) => <li key={e}>{e}</li>)}</ul></div>}
      </section>
      <section className="panel">
        <h2>The standard</h2>
        <p>Tick what is critical in your organisation. A critical flaw that a lead passes puts that stage on hold, whatever the average says.</p>
        <div className="scroll">
          <table>
            <thead><tr><th>Critical</th><th>Flag</th><th>Flaw</th><th>What must be true</th><th>Read at</th></tr></thead>
            <tbody>
              {Object.entries(sample.standard).map(([k, c]) => (
                <tr key={k}>
                  <td><input type="checkbox" aria-label={`${c.name} is critical`} checked={settings.critical.includes(k)}
                    onChange={(e) => onSettings({ ...settings, critical: e.target.checked ? [...settings.critical, k].sort() : settings.critical.filter((x) => x !== k) })} /></td>
                  <td><code>{k}</code></td><td>{c.name}</td><td>{c.looks_for}</td>
                  <td>{c.stages.map((s) => sample.stages[s]).join(", ")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
