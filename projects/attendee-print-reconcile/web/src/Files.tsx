import { useRef, useState } from "react";
import { COLUMNS, FILE_LABEL, parseText, toText } from "./engine/read";
import type { FileKind } from "./engine/types";
import { readChosen, saveWorkbook } from "./excel";
import { EXPORTS } from "./sample";
import type { Result, SourceFile, Work } from "./state";

const ABOUT: Record<FileKind, string> = {
  registration: "Every registration with its status, cancelled ones included.",
  client: "Speakers and VIPs as the client sees them. May stay empty.",
  printed: "What went to the badge printer last time. Empty before the first run.",
};

export function Files({ work, result, change }: { work: Work; result: Result; change: (kind: FileKind, f: SourceFile) => void }) {
  return (
    <section id="files">
      <h2>The three files</h2>
      <p>Use your own: choose an .xlsx or .csv, or paste rows from Excel. They are read in this browser tab and are not uploaded.</p>
      <div className="files">
        {(["registration", "client", "printed"] as const).map((kind) => <OneFile key={kind} {...{ kind, work, result, change }} />)}
      </div>
    </section>
  );
}

function OneFile({ kind, work, result, change }: { kind: FileKind; work: Work; result: Result; change: (kind: FileKind, f: SourceFile) => void }) {
  const f = work.files[kind], read = result.reads[kind], problem = result.problems.find((p) => p.kind === kind);
  const input = useRef<HTMLInputElement>(null);
  const [error, setError] = useState("");
  const load = async (chosen: File | undefined) => {
    if (!chosen) return;
    try {
      const t = await readChosen(chosen);
      change(kind, { name: chosen.name, text: typeof t === "string" ? t : toText(t), mapping: {} });
      setError("");
    } catch (e) {
      setError((e as Error).message);
    }
  };
  return (
    <div className="file" onDragOver={(e) => e.preventDefault()} onDrop={(e) => (e.preventDefault(), void load(e.dataTransfer.files[0]))}>
      <h3>{FILE_LABEL[kind]}</h3>
      <p className="about">{ABOUT[kind]}</p>
      <p><b>{f.name}</b>, {read.rows.length} {read.rows.length === 1 ? "row" : "rows"} read{read.unreadable.length > 0 && `, no name in row ${read.unreadable.slice(0, 8).join(", ")}`}</p>
      {(problem || error) && <p className="alert" role="alert">{error || problem!.text}</p>}
      <div className="row">
        <button onClick={() => input.current?.click()}>Choose a file</button>
        <button className="link" onClick={() => void saveWorkbook(`${kind}.xlsx`, [{ sheet: "Sheet1", rows: parseText(f.text) }]).catch(() => setError("The file could not be saved in this browser."))}>Save as Excel</button>
        {kind !== "registration" && f.text && <button className="link" onClick={() => { setError(""); change(kind, { name: "No file", text: "", mapping: {} }); }}>Empty it</button>}
        <input ref={input} type="file" hidden accept=".xlsx,.csv,.txt,.tsv" aria-label={`${FILE_LABEL[kind]} file`} onChange={(e) => { void load(e.target.files?.[0]); e.target.value = ""; }} />
      </div>
      {kind === "registration" && (
        <label className="pick">Or take a sample export
          <select value={Object.entries(EXPORTS).find(([, x]) => x.text === f.text)?.[0] ?? ""} onChange={(e) => {
            const x = EXPORTS[e.target.value as keyof typeof EXPORTS];
            if (x) change(kind, { name: x.label, text: x.text, mapping: {} });
          }}>
            <option value="" disabled>Your own file</option>
            {Object.entries(EXPORTS).map(([k, x]) => <option key={k} value={k}>{x.label}</option>)}
          </select>
        </label>
      )}
      <details>
        <summary>Edit or paste rows</summary>
        <textarea spellCheck={false} rows={8} value={f.text} aria-label={`Rows of the ${FILE_LABEL[kind].toLowerCase()}`} onChange={(e) => change(kind, { name: f.name.endsWith("(edited)") ? f.name : `${f.name} (edited)`, text: e.target.value, mapping: f.mapping })} />
      </details>
      <details open={problem ? true : undefined}>
        <summary>Which column is which</summary>
        <div className="mapping">
          {COLUMNS[kind].map((c) => (
            <label key={c.id}>{c.label}
              <select value={read.mapping[c.id] ?? -1} onChange={(e) => change(kind, { ...f, mapping: { ...f.mapping, [c.id]: Number(e.target.value) } })}>
                <option value={-1}>Not in this file</option>
                {read.headings.map((h, i) => <option key={i} value={i}>{h || `Column ${i + 1}`}</option>)}
              </select>
            </label>
          ))}
        </div>
      </details>
    </div>
  );
}
