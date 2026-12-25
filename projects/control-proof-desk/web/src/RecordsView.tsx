import { useState } from "react";
import { newDesk, takeExport, type Desk } from "./desk";
import { plural } from "./engine";
import { FILES, FILE_NAMES, parseAll, parseTime, type FileName, type Problem, type Texts } from "./records";

type Props = { desk: Desk; draft: Texts; setDraft: (t: Texts) => void; show: (d: Desk, step: number | null) => void };
const lines = (t: string) => Math.max(0, t.split("\n").filter((l) => l.trim()).length - 1);

export function RecordsView({ desk, draft, setDraft, show }: Props) {
  const [file, setFile] = useState<FileName>("accounts");
  const [time, setTime] = useState(new Date(desk.asOf + 86400000).toISOString().slice(0, 16));
  const [problems, setProblems] = useState<Problem[]>([]);
  const [error, setError] = useState("");
  const edit = (text: string) => { setDraft({ ...draft, [file]: text }); setProblems([]); setError(""); };

  function run(newer: boolean) {
    const t = parseTime(time);
    setProblems([]);
    if (t === null) return setError("Give the time of the export.");
    const found = parseAll(draft, t).problems;
    if (found.length) { setProblems(found); return setError(`${plural(found.length, "line")} cannot be read. Nothing was run.`); }
    const d = newer ? takeExport(desk, draft, t) : newDesk(draft, t, desk);
    if (typeof d === "string") return setError(d);
    setError("");
    show(d, null);
  }
  async function upload(f: File | undefined) {
    if (!f) return;
    if (f.size > 5_000_000) return setError("The file is larger than 5 MB. Export a shorter period.");
    // The mark that Excel puts at the start is kept, so that the SHA-256 in the evidence record matches the file.
    try { edit(new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(await f.arrayBuffer())); }
    catch { setError("This is not a CSV file in UTF-8. In Excel, choose Save as, then CSV UTF-8."); }
  }
  return (
    <section className="records">
      <h1>The seven exports behind the result</h1>
      <p>Change a line, paste your own export or open a CSV file. Nothing is uploaded: the tests run in this browser tab. Times without a zone are read as UTC. Separate several values in one field with |.</p>
      <div className="row files">{FILE_NAMES.map((f) => <button key={f} aria-pressed={f === file} onClick={() => setFile(f)}>{FILES[f].title} <small>{lines(draft[f])}</small></button>)}</div>
      <div className="panel">
        <h2>{file}.csv</h2>
        <p>{FILES[file].from}. Columns: {Object.keys(FILES[file].columns).join(", ")}.</p>
        <textarea aria-label={`${file}.csv`} spellCheck={false} wrap="off" value={draft[file]} onChange={(e) => edit(e.target.value)} />
        <label className="upload">Open a CSV file for {FILES[file].title}<input type="file" accept=".csv,.txt,.tsv" onChange={(e) => { upload(e.target.files?.[0]); e.target.value = ""; }} /></label>
      </div>
      <div className="strip">
        <label><span>Time of this export (UTC)</span><input type="datetime-local" value={time} onChange={(e) => setTime(e.target.value)} /></label>
        <button className="main" onClick={() => run(true)}>Run as a newer export</button>
        <button onClick={() => run(false)}>Start over with these records</button>
      </div>
      <p className="hint">A newer export keeps your decisions and shows what was really fixed. Starting over drops them.</p>
      {error && <p className="error" role="alert">{error}</p>}
      {problems.length > 0 && <ul className="problems">{problems.slice(0, 20).map((p, i) => <li key={i}><button className="link" onClick={() => setFile(p.file)}>{p.file}.csv line {p.line}</button> {p.text}</li>)}
        {problems.length > 20 && <li>and {problems.length - 20} more</li>}</ul>}
    </section>
  );
}
