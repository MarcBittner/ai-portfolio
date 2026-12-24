import type { Exported, Label, Recheck } from "./types";
import { sayDay, short } from "./view";

const CHOICE = { A: "A is better", B: "B is better", same: "About the same", neither: "Neither" } as const;

export function Ledger({ labels, results, exported, onPin, onOpen, onDelete, onDownload }: {
  labels: Label[]; results: Record<string, Recheck>; exported: Exported | null;
  onPin: (l: Label) => void; onOpen: (l: Label) => void; onDelete: (l: Label) => void; onDownload: () => void;
}) {
  return (
    <section className="ledger" id="saved" aria-label="Saved labels">
      <h2>Saved labels</h2>
      <p>Each label is judged again with the newest sources. One that no longer holds stays out of the training file.</p>
      {labels.length === 0 ? <p className="empty">No labels yet. Save one above.</p> : (
        <div className="scroll">
          <table>
            <thead><tr><th>Question</th><th>Label</th><th>Judged with sources of</th><th>Today</th><th>Action</th></tr></thead>
            <tbody>
              {labels.map((l) => {
                const r = results[l.id];
                return (
                  <tr key={l.id}>
                    <td className="q">{short(l.question, 110)}</td>
                    <td data-h="Label: ">{CHOICE[l.choice]}</td>
                    <td data-h="Judged with sources of ">{sayDay(l.as_of)}{l.pinned && <><br /><small>date pinned to the prompt</small></>}</td>
                    <td className="today">
                      {!r ? "Checking" : r.holds ? <span className="tag agree">Holds</span> : <span className="tag critical">No longer holds</span>}
                      {r && !r.holds && <p>{r.why}</p>}
                      {r && r.changed.length > 0 && (
                        <details><summary>What changed</summary>
                          <ul>{r.changed.map((c, n) => (
                            <li key={n}><b>{c.answer}: {short(c.quote, 60)}</b><br />Then: {c.was}<br />Now: {c.now}{c.ref && ` (${c.ref})`}</li>
                          ))}</ul>
                        </details>
                      )}
                    </td>
                    <td className="acts">
                      <button type="button" onClick={() => onOpen(l)}>Label again</button>
                      {(l.pinned || (r && !r.holds)) && <button type="button" onClick={() => onPin(l)}>{l.pinned ? "Unpin the date" : "Pin the date"}</button>}
                      <button type="button" className="quiet" onClick={() => onDelete(l)}>Delete</button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      <button type="button" className="main" disabled={labels.length === 0} onClick={onDownload}>Download training file</button>
      {exported && (
        <p role="status">{exported.rows.length} {exported.rows.length === 1 ? "row" : "rows"} in the file, {exported.held_back.length} held back.</p>
      )}
      <p><small>Pin the date when an answer was right on its day. The prompt in the file then starts with "Answer as of" and that day.</small></p>
    </section>
  );
}
