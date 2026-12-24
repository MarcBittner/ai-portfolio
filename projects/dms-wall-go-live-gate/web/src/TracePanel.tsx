import { useEffect, useRef, useState } from "react";
import { call } from "./api";
import type { Picked } from "./App";
import type { Files, Trace } from "./types";

const SAYS = {
  breach: "finds a document the DMS bars",
  missing: "cannot find a document the DMS allows",
  ok: "gets the same answer on both sides",
};

export function TracePanel({ files, picked, names, writing, onDoc, onTicket }: {
  files: Files; picked: Picked; names: Record<string, string>; writing: boolean; onDoc: (doc: string) => void; onTicket: () => void;
}) {
  const [trace, setTrace] = useState<Trace>();
  const [error, setError] = useState("");
  const box = useRef<HTMLElement>(null);

  useEffect(() => {
    let live = true;
    call<Trace>("/api/trace", { files, person: picked.person, doc: picked.doc }).then(
      (t) => { if (live) { setTrace(t); setError(""); } },
      (e: Error) => { if (live) { setTrace(undefined); setError(e.message); } });
    return () => { live = false; };
  }, [files, picked.person, picked.doc]);
  const shown = trace !== undefined;
  useEffect(() => { if (shown) box.current?.scrollIntoView({ behavior: "smooth", block: "start" }); }, [shown]);

  if (error) return <section className="panel"><p className="hint">This document is no longer in the comparison ({error}).</p></section>;
  if (!trace) return null;
  return (
    <section className="panel trace" ref={box}>
      <h2>{trace.name} {SAYS[trace.kind]}</h2>
      <div className="row">
        <label>Document{" "}
          <select value={picked.doc} onChange={(e) => onDoc(e.target.value)}>
            {picked.docs.map((d) => <option key={d} value={d}>{d} {names[d]}</option>)}
          </select>
        </label>
        <span>{trace.workspace} {trace.workspace_name}</span>
      </div>
      <div className="scroll">
        <table className="steps">
          <thead><tr><th scope="col">Step</th><th scope="col">DMS, today</th><th scope="col">Library, as copied</th></tr></thead>
          <tbody>
            {trace.steps.map((s) => (
              <tr key={s.step} className={s.ok ? "" : "differs"}>
                <th scope="row">{s.step}{!s.ok && <em>differs</em>}</th>
                <td data-side="DMS, today">{s.dms}</td>
                <td data-side="Library, as copied">{s.library}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <details>
        <summary>Show the export rows behind these steps</summary>
        <div className="scroll">
          <table className="rows">
            <tbody>{trace.steps.flatMap((s) => s.rows.map(([file, row], i) => (
              <tr key={s.step + i}><th scope="row">{file}</th><td><code>{row}</code></td></tr>
            )))}</tbody>
          </table>
        </div>
      </details>
      {trace.causes.map((c) => <p key={c.id} className="cause"><b>{c.title}.</b> {c.why}</p>)}
      {trace.kind !== "ok" && !writing && <button onClick={onTicket}>Write the ticket</button>}
    </section>
  );
}
