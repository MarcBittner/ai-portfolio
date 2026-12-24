import { useState } from "react";
import { diffLines } from "./core/diff";

const MARK = { add: "+", del: "-", same: " " };

interface Props {
  base: string;
  code: string;
  proposed: string;
  stale: boolean;
  running: boolean;
  onEdit: (code: string) => void;
  onReplay: () => void;
}

export function CodePanel({ base, code, proposed, stale, running, onEdit, onReplay }: Props) {
  const [editing, setEditing] = useState(false);
  return (
    <section className="panel" aria-labelledby="code-title">
      <h2 id="code-title">The change</h2>
      <div className="row">
        <button aria-pressed={!editing} onClick={() => setEditing(false)}>Show diff</button>
        <button aria-pressed={editing} onClick={() => setEditing(true)}>Edit code</button>
        <button className="primary" onClick={onReplay} disabled={running}>{running ? "Replaying" : "Replay"}</button>
        <button onClick={() => onEdit(proposed)} disabled={code === proposed}>Restore the proposed code</button>
        {stale && <span className="stale">Edited since the last replay</span>}
      </div>
      {editing ? (
        <textarea className="code" aria-label="Code of the quoting rule" spellCheck={false} wrap="off" value={code} onChange={(e) => onEdit(e.target.value)} />
      ) : (
        <div className="scroll code" tabIndex={0} aria-label="Difference between today's code and the proposed code">
          <table className="diff">
            <tbody>
              {diffLines(base, code).map((l, i) => (
                <tr key={i} className={l.kind}><td className="no">{l.newNo ?? l.oldNo}</td><td>{MARK[l.kind]} {l.text}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="note">The code runs in this browser, in a worker of its own. It is stopped after 4 seconds.</p>
    </section>
  );
}
