import { useState } from "react";
import { call } from "./api";
import type { Desk, Pilot, Review } from "./types";

function save(text: string, name: string, type: string) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function Memo({ review }: { review: Review }) {
  const [state, setState] = useState("Copy the memo");
  return (
    <>
      <p><a href="#/">← Back to the quarter</a></p>
      <h1>Memo for leadership</h1>
      <p className="lead">Written by code from the plan on the desk. Change the plan and the memo changes with it.</p>
      <div className="buttons">
        <button className="primary" onClick={() => {
          const failed = () => setState("Copy failed. Select the text.");
          if (navigator.clipboard) navigator.clipboard.writeText(review.memo).then(() => setState("Copied"), failed); else failed();
        }}>{state}</button>
        <button onClick={() => save(review.memo, "ai-pilot-memo.txt", "text/plain")}>Download as text</button>
      </div>
      <pre className="card memo">{review.memo}</pre>
    </>
  );
}

interface Props { desk: Desk; busy: boolean; commit: (d: Desk, what: string) => Promise<string | null> }

export function Table({ desk, busy, commit }: Props) {
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);

  async function attempt(work: () => Promise<string | null | void>) {
    setError(null); setDone(null);
    try { setError((await work()) ?? null); } catch (e) { setError((e as Error).message); }
  }
  const current = () => call<{ csv: string }>("/api/to-csv", { pilots: desk.pilots });
  return (
    <>
      <p><a href="#/">← Back to the quarter</a></p>
      <h1>Your own pilots</h1>
      <p className="lead">Up to 14 pilots, one row each. Start from the pilots on the desk and overwrite them with yours.
        Your numbers stay in this browser. The server counts them and keeps nothing.</p>
      <section className="card">
        <label className="wide"><span>Table with a header row</span>
          <textarea rows={12} value={text} maxLength={100000} wrap="off" spellCheck={false}
            placeholder="name,team,comparison,ai_units,ai_successes,annual_units,value_kind,…"
            onChange={(e) => setText(e.target.value)} /></label>
        <label className="wide"><span>Or open a CSV file</span>
          <input type="file" accept=".csv,text/csv,text/plain" onChange={(e) => {
            const input = e.target, file = input.files?.[0];
            if (file) void attempt(async () => {
              if (file.size > 100_000) return "This file is larger than 100 KB.";
              setText(await file.text());
              input.value = "";
            });
          }} /></label>
        <div className="buttons">
          <button className="primary" disabled={busy || !text.trim()} onClick={() => attempt(async () => {
            const got = await call<{ pilots: Pilot[] }>("/api/from-csv", { csv: text });
            const problem = await commit({ ...desk, pilots: got.pilots }, "Your table loaded");
            if (!problem) setDone(`${got.pilots.length} pilots are on the desk now.`);
            return problem;
          })}>Load this table</button>
          <button onClick={() => attempt(async () => setText((await current()).csv))}>Fill in the pilots on the desk</button>
          <button onClick={() => attempt(async () => save((await current()).csv, "ai-pilots.csv", "text/csv"))}>Download as CSV</button>
        </div>
        {error && <p className="error" role="alert">{error}</p>}
        {done && <p>{done} <a href="#/">See the plan</a></p>}
      </section>
      <section className="card">
        <h2>The columns that need care</h2>
        <ul>
          <li><b>comparison</b>: random, before or none. Only random can count as money.</li>
          <li><b>value_kind</b>: orders or hours. Orders need <b>orders_per_success</b>. Hours need <b>minutes_per_success</b>, <b>hourly_cost</b> and <b>budget_cut</b>.</li>
          <li><b>ai_</b> columns are the group with the tool, <b>control_</b> columns the group without it.</li>
          <li><b>takes_from</b>: the name of another pilot in the table that reaches the same people first.</li>
        </ul>
      </section>
    </>
  );
}
