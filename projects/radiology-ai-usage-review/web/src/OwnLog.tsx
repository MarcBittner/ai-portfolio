import { useMemo, useState } from "react";
import { COLUMNS, type ParsedLog, parseLog, toCsv } from "./core/log";
import { sampleLog } from "./core/sample";

const MAX_BYTES = 30_000_000;

export function OwnLog({ hasOwn, onLoad }: { hasOwn: boolean; onLoad: (log: ParsedLog, sameSite: boolean) => void }) {
  const [text, setText] = useState("");
  const [same, setSame] = useState(hasOwn);
  const [error, setError] = useState("");
  const example = useMemo(() => URL.createObjectURL(new Blob([toCsv(sampleLog("harrowfell"))], { type: "text/csv" })), []);
  const read = (content: string) => {
    const log = parseLog(content);
    if (log.refusal) setError(log.refusal);
    else onLoad(log, same);
  };
  const file = async (f: File | undefined) => {
    if (!f) return;
    if (f.size > MAX_BYTES) return setError("This file is over 30 MB. Export fewer weeks.");
    let content: string;
    try { content = await f.text(); } catch { return setError("The browser could not read this file. Choose it again, or paste the text."); }
    read(content);
  };
  return (
    <section className="panel">
      <h2>Use your own log</h2>
      <p className="lead">One line per X-ray, as CSV. It is read in this browser tab and not uploaded. A file with a patient column, or a column of NHS numbers, is refused.</p>
      <div className="row">
        <label className="field"><span>Choose a CSV file</span><input type="file" accept=".csv,.txt,text/csv" onChange={(e) => { void file(e.target.files?.[0]); e.target.value = ""; }} /></label>
        <a className="quiet" href={example} download="example-log.csv">Download an example log</a>
      </div>
      {hasOwn && <label className="tick"><input type="checkbox" checked={same} onChange={(e) => setSame(e.target.checked)} /> A later log of the same trust: check the agreed fixes against it</label>}
      <label className="field full"><span>Or paste it here, header line first</span><textarea rows={8} value={text} onChange={(e) => setText(e.target.value)} placeholder={COLUMNS.join(",")} /></label>
      <button onClick={() => read(text)} disabled={!text.trim()}>Read the pasted log</button>
      {error && <p className="warn" role="alert">{error}</p>}
      <details open>
        <summary>The columns</summary>
        <div className="scroll"><table><tbody>
          <tr><td>study_id, device, study_description, referral_source</td><td>Text. Use a study number that is not a patient number</td></tr>
          <tr><td>acquired_at, ai_sent_at, ai_result_at, result_opened_at, report_signed_at</td><td>2026-11-02 09:00 or 02/11/2026 09:00. Empty when it did not happen</td></tr>
          <tr><td>age</td><td>Whole years</td></tr>
          <tr><td>ai_status</td><td>OK, or the reason there is no result</td></tr>
          <tr><td>ai_flag</td><td>URGENT, NONE or empty</td></tr>
          <tr><td>reader</td><td>A code, not a name</td></tr>
        </tbody></table></div>
      </details>
    </section>
  );
}
