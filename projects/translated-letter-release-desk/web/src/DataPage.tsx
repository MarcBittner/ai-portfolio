import { useState } from "react";
import { MAX_READS, MAX_STREAMS, parseTables, readsCsv, streamsCsv } from "./parse";
import { num } from "./parts";
import type { State } from "./store";
import type { Read, Stream } from "./types";

const MAX_CHARS = 2_000_000;

export function DataPage({ state, use }: { state: State; use: (streams: Stream[], reads: Read[]) => void }) {
  const [streams, setStreams] = useState(() => streamsCsv(state.streams));
  const [reads, setReads] = useState(() => readsCsv(state.reads));
  const [errors, setErrors] = useState<string[]>([]);
  const open = (put: (t: string) => void) => async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (file.size > MAX_CHARS) return setErrors([`${file.name} is larger than 2 MB.`]);
    put(await file.text());
    setErrors([]);
  };
  return (
    <>
      <h1>Use your own letters and reads</h1>
      <p className="lead">Edit the tables, paste from a spreadsheet, or open a CSV file. They stay in this browser tab.</p>
      <section>
        <h2><label htmlFor="streams">Letters</label></h2>
        <p className="note top">One line for each partner, letter and language. <b>stakes</b> is rights, action or information. <b>fixed_percent</b> is the share without free text. <b>sent_unread</b> is how many went out unread on this version.</p>
        <textarea id="streams" rows={9} wrap="off" value={streams} maxLength={MAX_CHARS} onChange={(e) => setStreams(e.target.value)} />
        <label className="file">Open a CSV file <input type="file" accept=".csv,.tsv,.txt,text/csv" onChange={open(setStreams)} /></label>
      </section>
      <section>
        <h2><label htmlFor="reads">Reads</label></h2>
        <p className="note top">One line for each batch somebody read. <b>qualified</b> is yes when the reader passed a language test. This table may stay empty.</p>
        <textarea id="reads" rows={9} wrap="off" value={reads} maxLength={MAX_CHARS} onChange={(e) => setReads(e.target.value)} />
        <label className="file">Open a CSV file <input type="file" accept=".csv,.tsv,.txt,text/csv" onChange={open(setReads)} /></label>
      </section>
      {errors.length > 0 && <ul className="warn" role="alert">{errors.slice(0, 8).map((e, i) => <li key={i}>{e}</li>)}{errors.length > 8 && <li>And {num(errors.length - 8)} more.</li>}</ul>}
      <div className="actions">
        <button onClick={() => { const r = parseTables(streams, reads); setErrors(r.errors); if (!r.errors.length) use(r.streams, r.reads); }}>Use these tables</button>
        <span className="note">At most {num(MAX_STREAMS)} letters and {num(MAX_READS)} batches. Open errors and planned fixed texts are cleared.</span>
      </div>
    </>
  );
}
