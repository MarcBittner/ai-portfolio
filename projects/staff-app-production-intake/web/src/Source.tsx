import { useEffect, useRef, useState } from "react";
import type { Check, Files, Place } from "./types";

export function Source({ files, checks, place, onPick, onSave }:
  { files: Files; checks: Check[]; place: Place | null; onPick: (p: Place) => void; onSave: (f: Files) => void }) {
  const names = Object.keys(files);
  const found = checks.filter((c) => c.state !== "proven").flatMap((c) => c.findings.map((f) => ({ ...f, id: c.id })));
  const first = found.find((f) => f.file)?.file ?? names[0];
  const [chosen, setChosen] = useState(first);
  const [text, setText] = useState<string | null>(null);
  const box = useRef<HTMLDivElement>(null);
  const file = names.includes(chosen) ? chosen : names[0];

  useEffect(() => { if (place) { setChosen(place.file); setText(null); } }, [place]);
  useEffect(() => {
    const line = place && place.file === file && box.current?.querySelector<HTMLElement>(`[data-line="${place.line}"]`);
    if (line && box.current) box.current.scrollTop = line.offsetTop - 60;
  }, [place, file, text]);

  const lines = (files[file] ?? "").replace(/\n$/, "").split("\n");
  return (
    <section className="source">
      <h2>Source code</h2>
      <div className="tabs" role="tablist">{names.map((n) => {
        const count = found.filter((f) => f.file === n).length;
        return <button key={n} role="tab" aria-selected={n === file} onClick={() => { setText(null); setChosen(n); }}>{n}{count > 0 && <i>{count}</i>}</button>;
      })}</div>
      {text === null ? (
        <div className="lines" ref={box} tabIndex={0} aria-label={file}>{lines.map((l, i) => {
          const here = found.filter((f) => f.file === file && f.line === i + 1);
          const at = place?.file === file && place.line === i + 1;
          return (
            <div key={i} data-line={i + 1} className={`${here.length ? "hit" : ""} ${at ? "at" : ""}`}>
              <span className="no">{i + 1}</span><code>{l || " "}</code>
              {here.map((f) => <button key={f.key} className="mark" onClick={() => onPick(f)}>{f.id}: {f.message}</button>)}
            </div>
          );
        })}</div>
      ) : <textarea aria-label={`Edit ${file}`} spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} />}
      <div className="row">
        {text === null ? <button onClick={() => setText(files[file])}>Edit this file</button> : (
          <><button className="primary" onClick={() => { onSave({ ...files, [file]: text }); setText(null); }}>Check again</button>
            <button onClick={() => setText(null)}>Cancel</button></>
        )}
        <small>The code is read, never run.</small>
      </div>
    </section>
  );
}
