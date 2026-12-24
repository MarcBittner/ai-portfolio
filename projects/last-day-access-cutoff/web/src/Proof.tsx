import { useState } from "react";
import { cell } from "./engine/csv";
import { checkLog, readLog, STATE, type LogRow } from "./engine/proof";
import { sampleLog } from "./engine/run";
import { clock, toLocal } from "./engine/time";
import type { Run, Way } from "./engine/types";
import { readFile } from "./files";

interface Props {
  ways: Way[]; run: Run; leaves: number; finished: boolean; log: string; setLog: (s: string) => void;
  onReopen: (w: Way, at: number, end: number) => void; onAdd: (r: LogRow, end: number) => void;
}

export function Proof({ ways, run, leaves, finished, log, setLog, onReopen, onAdd }: Props) {
  const [error, setError] = useState("");
  const parsed = log.trim() ? readLog(log, leaves) : null;
  const errors = error ? [error] : (parsed?.errors ?? []);
  const result = parsed && !parsed.errors.length ? checkLog(ways, run.done, run.forced, parsed.rows) : null;
  const end = parsed?.rows[parsed.rows.length - 1]?.at ?? 0;
  const row = (r: LogRow) => `${clock(leaves, r.at)}: ${r.event ? `${r.event} (${r.outcome})` : r.outcome}`;
  const rank = ["used-after", "still-open", "no-proof", "closed"];
  const verdicts = result && [...result.verdicts].sort((a, b) => rank.indexOf(a.state) - rank.indexOf(b.state));
  const stamp = (at: number) => toLocal(leaves + at * 60000).replace("T", " ");

  return (
    <section className="panel" id="proof">
      <h2>Check it against the log</h2>
      <p>A ticked step is a claim. The access log is the proof. Paste lines with <code>time,way,event,outcome</code>, where outcome is ok, refused or removed.</p>
      <div className="row">
        <button disabled={!finished} onClick={() => { setError(""); setLog(sampleLog(ways, run, stamp, cell)); }}>Load the next morning's log</button>
        <label className="file">Open a log file
          <input type="file" accept=".csv,.txt" onChange={async (e) => {
            try { setError(""); const t = await readFile(e.target); if (t) setLog(t); } catch (x) { setError((x as Error).message); }
          }} />
        </label>
        <small>{finished ? "The log from the button is invented. For a real leaver, use your own." : "The sample log is there once every step is done."}</small>
      </div>
      <textarea aria-label="Access log" rows={5} value={log} placeholder="time,way,event,outcome" onChange={(e) => { setError(""); setLog(e.target.value); }} />
      {errors.length > 0 && <Errors list={errors} />}
      {verdicts && (
        <>
          <p className={`verdict ${verdicts.every((v) => v.state === "closed") && !result.unlisted.length ? "good" : "bad"}`} role="status">
            {verdicts.filter((v) => v.state === "closed").length} of {verdicts.length} ways are proven closed.
            {result.unlisted.length > 0 && ` ${result.unlisted.length} ${result.unlisted.length === 1 ? "way in was" : "ways in were"} not on the list.`}
          </p>
          <div className="scroll">
            <table className="proof">
              <thead><tr><th scope="col">Way in</th><th scope="col">What the log says</th><th scope="col">Line</th><th scope="col"><span className="sr">Action</span></th></tr></thead>
              <tbody>
                {result.unlisted.map((r) => (
                  <tr key={r.way} className="late">
                    <th scope="row">{r.way}</th><td><b>Not on the list</b></td><td data-label="Line">{row(r)}</td>
                    <td><button onClick={() => onAdd(r, end)}>Add it and plan a step</button></td>
                  </tr>
                ))}
                {verdicts.map((v) => {
                  const w = ways.find((x) => x.id === v.wayId)!;
                  return (
                    <tr key={v.wayId} className={v.state === "used-after" ? "late" : ""}>
                      <th scope="row">{w.name}</th>
                      <td><b>{STATE[v.state]}</b>{v.usedInWindow.length > 0 && <small>Also used before it closed: {v.usedInWindow.map(row).join("; ")}</small>}</td>
                      <td data-label="Line">{v.row ? row(v.row) : "none"}</td>
                      <td>{v.state === "used-after" && (w.handsOn !== null
                        ? <button onClick={() => onReopen(w, v.row!.at, end)}>Reopen this way</button>
                        : <small>No step on your list closes it. Edit the row first.</small>)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}

export function Errors({ list }: { list: string[] }) {
  return (
    <ul role="alert">
      {list.slice(0, 8).map((e, i) => <li key={i}>{e}</li>)}
      {list.length > 8 && <li>and {list.length - 8} more.</li>}
    </ul>
  );
}
