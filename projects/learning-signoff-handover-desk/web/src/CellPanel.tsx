import { useState } from "react";
import { call, download, messages } from "./api";
import type { Cell, Moved, Row, Sample, Settings } from "./types";
import { STATE } from "./view";

export function CellPanel({ cell, rows, settings, sample, has, onOpen, onMoved }: {
  cell: Cell; rows: Row[]; settings: Settings; sample: Sample; has: (id: string) => boolean;
  onOpen: (id: string) => void; onMoved: (m: Moved) => void;
}) {
  const [practice, setPractice] = useState<{ text: string; key: string[] }>();
  const [caught, setCaught] = useState<string[]>([]);
  const [error, setError] = useState<string[]>([]);
  const name = (f: string) => sample.standard[f].name;
  const list = (f: string[]) => (f.length ? f.map(name).join(", ") : "nothing");
  const here = rows.filter((r) => r.group === cell.group && r.stage === cell.stage);
  const reads = here.filter((r) => r.lead_flags && r.second_flags).reverse();
  const due = here.filter((r) => r.status === "due" && !r.second_flags);
  const missed = Object.entries(cell.missed);

  const attempt = async (job: () => Promise<void>) => {
    setError([]);
    try { await job(); } catch (e) { setError(messages(e)); }
  };

  return (
    <section className="panel" id="work" aria-label="Evidence for this sign-off">
      <h2>{cell.group}, {sample.stages[cell.stage]} <span className={`tag ${cell.state}`}>{STATE[cell.state].name}</span></h2>
      <p><b>{cell.reason}</b> {cell.next_step}</p>
      <div className="split">
        <div>
          <h3>Due this week</h3>
          {due.length === 0 && <p className="muted">Nothing left to read here.</p>}
          <ul className="lines">
            {due.map((r) => (
              <li key={r.work_id}>
                <span><b>{r.work_id}</b> {r.title}</span>
                <button className="quiet" onClick={() => onOpen(r.work_id)}>{has(r.work_id) ? "Open the text" : "Open"}</button>
              </li>
            ))}
          </ul>
          {missed.length > 0 && <>
            <h3>What to coach</h3>
            <ul>{missed.map(([f, n]) => <li key={f}><b>{name(f)}</b>, missed {n}×. Ask the lead: “{sample.standard[f].ask}”</li>)}</ul>
          </>}
          {cell.state !== "solo" && cell.state !== "empty" && !practice && (
            <button className="quiet" onClick={() => attempt(async () => {
              setPractice(await call("/api/practice", { rows, settings, group: cell.group, stage: cell.stage }));
              setCaught([]);
            })}>Build a practice piece</button>
          )}
        </div>
        <div>
          <h3>Double reads, newest first</h3>
          <div className="scroll">
            <table>
              <thead><tr><th>Piece</th><th>Lead flagged</th><th>Second reader found</th><th>Missed</th></tr></thead>
              <tbody>
                {reads.map((r) => {
                  const gone = r.second_flags!.filter((f) => !r.lead_flags!.includes(f));
                  const critical = gone.some((f) => settings.critical.includes(f));
                  return (
                    <tr key={r.work_id} className={gone.length === 0 ? "" : critical ? "bad" : "weak"}>
                      <td className="id">{r.work_id}<br /><small>{r.date}{r.status === "practice" ? ", practice" : ""}</small></td>
                      <td>{list(r.lead_flags!)}</td><td>{list(r.second_flags!)}</td>
                      <td>{gone.length ? <b>{gone.map((f) => name(f) + (settings.critical.includes(f) ? " (critical)" : "")).join(", ")}</b> : "nothing"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            {reads.length === 0 && <p className="muted">No piece has been read twice yet.</p>}
          </div>
        </div>
      </div>
      {practice && (
        <div className="practice">
          <h3>Practice piece with two planted flaws</h3>
          <p>Give the lead the text without the key. A miss here never puts the stage on hold: practice is where missing is allowed.</p>
          <div className="paper" tabIndex={0}>{practice.text}</div>
          <button className="quiet" onClick={() => download("practice-piece.txt", practice.text, "text/plain")}>Download the text without the key</button>
          <details>
            <summary>Answer key, and what the lead caught</summary>
            {practice.key.map((k) => (
              <label key={k} className="check">
                <input type="checkbox" checked={caught.includes(k)}
                  onChange={(e) => setCaught(e.target.checked ? [...caught, k] : caught.filter((x) => x !== k))} />
                <span><b>{name(k)}</b>, the lead caught this</span>
              </label>
            ))}
            <button onClick={() => attempt(async () => {
              onMoved(await call<Moved>("/api/practice/record", {
                rows, settings, group: cell.group, stage: cell.stage, key: practice.key, caught }));
              setPractice(undefined);
            })}>Record the practice result</button>
          </details>
        </div>
      )}
      {error.length > 0 && <p role="alert">{error.join(" ")}</p>}
    </section>
  );
}
