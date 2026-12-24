import { useState } from "react";
import { call } from "./api";
import { Num } from "./Num";
import type { Count, Evidence, Trust } from "./types";
import { percent } from "./view";

export function Grader({ t, sample, edit }: { t: Trust; sample: string; edit: (id: string, change: Partial<Evidence>) => void }) {
  const [text, setText] = useState("");
  const [from, setFrom] = useState(3);
  const [count, setCount] = useState<Count | null>(null);
  const [error, setError] = useState("");
  const change = (s: string) => { setText(s); setCount(null); setError(""); };
  const read = async () => {
    setError(""); setCount(null);
    try { setCount(await call<Count>("grader", { text, severe_from: from })); } catch (e) { setError((e as Error).message); }
  };
  return (
    <section>
      <h2>Can “{t.name}” replace a second human read?</h2>
      <p className="hint">Only severe cases count. Calling a severe finding harmless is the mistake that reaches a report.</p>
      <div className="row">
        <Num label="Severe cases checked" value={t.severe_checked} step="1" set={(severe_checked) => edit(t.id, { severe_checked })} />
        <Num label="Missed by the grader" value={t.missed} step="1" set={(missed) => edit(t.id, { missed })} />
        <Num label="Highest miss rate allowed, %" value={+(t.bar * 100).toFixed(2)} set={(n) => edit(t.id, { bar: n / 100 })} />
        <Num label="Reviewer hours per extra case" value={t.hours_per_case} set={(hours_per_case) => edit(t.id, { hours_per_case })} />
      </div>
      <p className={t.extra === 0 ? "say ok" : t.extra === null ? "say late" : "say wait"}>
        {t.seen === null ? "Nothing checked yet. " : `Missed ${percent(t.seen)} so far. With 95% confidence the true rate is at most ${percent(t.upper)}. `}
        {t.extra === 0 && "That clears the bar: it may work alone as soon as it is built."}
        {t.extra === null && "No practical number of further checks clears the bar at this rate. People keep reading everything."}
        {t.extra !== null && t.extra > 0 && `Not enough yet: ${t.extra} more severe cases must be read twice, ${t.extra_hours} reviewer hours, if misses go on at this rate. Until then it saves none.`}
      </p>
      <details>
        <summary>Count it from a double-read file</summary>
        <p className="hint">CSV with the columns transcript, expert, grader. Severity runs from 0 (harmless) to 4 (critical). The file is counted and not kept.</p>
        <textarea rows={6} aria-label="Double-read file" value={text} placeholder={"transcript,expert,grader\nt-0001,4,4\nt-0002,3,1"} onChange={(e) => change(e.target.value)} />
        <div className="row">
          <button className="quiet" onClick={() => change(sample)}>Load sample file</button>
          <input type="file" accept=".csv,text/csv" aria-label="Open a CSV file" onChange={async (e) => { const f = e.target.files?.[0]; if (f) change(await f.text()); }} />
          <label className="num"><span>Severe from</span>
            <select value={from} onChange={(e) => { setFrom(Number(e.target.value)); setCount(null); }}>{[1, 2, 3, 4].map((n) => <option key={n}>{n}</option>)}</select>
          </label>
          <button disabled={!text.trim()} onClick={read}>Count misses</button>
        </div>
        {error && <p role="alert">{error}</p>}
        {count && (
          <div>
            <p>{count.read} transcripts read twice. {count.severe_checked} severe, <b>{count.missed} missed</b>, {count.false_alarms} false alarms.
              {count.missed_ids.length > 0 && ` Missed: ${count.missed_ids.slice(0, 8).join(", ")}${count.missed > 8 ? " and more" : ""}.`}</p>
            <button onClick={() => edit(t.id, { severe_checked: count.severe_checked, missed: count.missed })}>Use these counts in the plan</button>
          </div>
        )}
      </details>
    </section>
  );
}
