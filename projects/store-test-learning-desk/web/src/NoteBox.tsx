import { useEffect, useState } from "react";
import { post, Refused } from "./api";
import type { Check, Note } from "./types";

export function NoteBox({ play, other, request }: { play: string; other: string; request: object }) {
  const [note, setNote] = useState<Note | null>(null);
  const [text, setText] = useState("");
  const [checks, setChecks] = useState<Check[]>([]);
  const [edited, setEdited] = useState(false);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const about = JSON.stringify(request) + play;
  // A note about older numbers must not stay on the screen.
  useEffect(() => { setNote(null); setChecks([]); setText(""); setProblem(""); }, [about]);

  const run = async (job: () => Promise<void>) => {
    setBusy(true);
    setProblem("");
    try { await job(); } catch (e) { setProblem(e instanceof Refused ? e.problems.join(" ") : String(e)); }
    setBusy(false);
  };
  const write = () => run(async () => {
    const n = await post<Note>("/api/brief", { ...request, play });
    setNote(n); setText(n.text); setChecks(n.checks); setEdited(false);
  });
  const check = () => run(async () => {
    setChecks((await post<{ checks: Check[] }>("/api/check", { ...request, play, text })).checks);
    setEdited(false);
  });
  const failed = checks.filter((c) => !c.ok).length;

  return (
    <div className="note">
      <h3>The note this store gets</h3>
      {!note ? <button disabled={busy} onClick={() => void write()}>{busy ? "Writing…" : "Write the note"}</button> : (
        <>
          <p className={`source ${note.source}`}>{note.why}</p>
          {note.rejected && <details><summary>Read the refused note</summary><p>{note.rejected.text}</p></details>}
          <label className="field wide"><span>Change the wording and check it again</span>
            <textarea rows={5} maxLength={4000} value={text} onChange={(e) => { setText(e.target.value); setEdited(true); }} /></label>
          <div className="chips">
            <button className="main" disabled={busy} onClick={() => void check()}>Check the wording</button>
            <button disabled={busy} onClick={() => { setText(`${text} It will lift sales by 33%, as ${other} saw.`); setEdited(true); }}>Add a bad sentence</button>
            <button disabled={busy} onClick={() => void write()}>Write it again</button>
          </div>
          <p role="status"><b>{edited ? "Changed since the last check." : failed ? `Do not send. ${failed} check${failed === 1 ? "" : "s"} failed.` : "May be sent. All checks passed."}</b></p>
          <ul className={`checks ${edited ? "stale" : ""}`}>
            {checks.map((c) => <li key={c.name} className={c.ok ? "ok" : "bad"}><b>{c.ok ? "OK" : "Failed"}</b> {c.name}. <span>{c.detail}</span></li>)}
          </ul>
        </>
      )}
      {problem && <div className="alert" role="alert">{problem}</div>}
    </div>
  );
}
