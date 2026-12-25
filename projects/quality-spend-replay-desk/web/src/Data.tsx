import { useState } from "react";
import { go, post, type Run } from "./App";
import type { Readings, Report, Sample } from "./types";
import { num, plural } from "./view";

const FOUND: Record<string, string> = { customer: "Customer", review: "Review", manual: "Manual test" };
const FROM: Record<string, string> = { you: "chosen by you", file: "from the file", rules: "placed by a rule", model: "read by the model" };

export function Defects({ r, s, run, quotes }: { r: Report; s: Sample; run: Run; quotes: Record<string, string> }) {
  const [busy, setBusy] = useState(false);
  const [answer, setAnswer] = useState<Readings | null>(null);
  const [error, setError] = useState("");
  const open = r.defects.filter((d) => !d.cause), customer = open.filter((d) => d.found_by === "customer").length;
  const why = (id: string) => answer?.readings.find((x) => x.id === id)?.why;
  async function read() {
    setBusy(true); setError("");
    try {
      const a = await post<Readings>("/api/read-notes", { notes: open.slice(0, 20).map(({ id, note }) => ({ id, note })) });
      setAnswer(a);
      const placed = a.readings.filter((x) => x.cause);
      const pick = (k: "cause" | "words") => Object.fromEntries(placed.map((x) => [x.id, x[k]]));
      // What the reader chose while the model was reading stays.
      if (placed.length) setError(await run((now) => ({ causes: { ...pick("cause"), ...now.causes }, quotes: { ...pick("words"), ...now.quotes } }), true));
    } catch (e) { setError((e as Error).message); }
    setBusy(false);
  }
  const choose = async (id: string, cause: string) => setError(await run((now) => ({ causes: { ...now.causes, [id]: cause }, quotes: { ...now.quotes, [id]: "" } }), true));
  return (
    <section>
      <h1>{open.length ? `${plural(open.length, "defect note")} without a cause` : "Each defect has a cause"}</h1>
      <p>The cause decides which test could have caught a defect. Rules place a note only when one cause fits. {customer ? "Until the others have a cause, no test gets credit for catching them." : ""}</p>
      {open.length > 0 && !s.model && <p><b>Choose a cause in the list below.</b> No language model is connected to suggest one.</p>}
      {open.length > 0 && s.model && <div className="row"><button className="main" onClick={read} disabled={busy}>{busy ? "Reading..." : "Read the open notes"}</button>
        <span className="soft">Sends the notes to a language model, which suggests a cause. A suggestion counts only with a quote from the note. You can also choose by hand.</span></div>}
      {answer && <p role="status"><b>{answer.source === "model" ? `Read by the model (${answer.label}).` : answer.why}</b> {plural(answer.readings.filter((x) => x.cause).length, "note")} placed. {open.length ? `${num(open.length)} still open.` : ""}</p>}
      {error && <p className="error" role="alert">{error}</p>}
      <p><button onClick={() => go("plan")}>Back to the plan</button></p>
      <div className="scroll"><table className="notes cards">
        <thead><tr><th>Change</th><th>Note</th><th>Found by</th><th>Repair</th><th>Cause</th></tr></thead>
        <tbody>{r.defects.map((d) => <tr key={d.id}>
          <td><b>{d.id}</b><small>{d.area}</small></td>
          <td>{d.note || "No note"}<small>{d.defect}, {d.author === "ai" ? "written by AI" : "written by a person"}, {d.risk} risk, line {d.line}</small></td>
          <td data-label="Found by">{FOUND[d.found_by]}</td><td data-label="Repair">{num(d.repair)} h</td>
          <td><select aria-label={`Cause of ${d.id}`} value={d.cause} onChange={(e) => choose(d.id, e.target.value)}><option value="">Not known</option>{Object.entries(s.causes).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
            <small>{d.cause ? `${d.source === "you" && quotes[d.id] ? `${FROM.model}: "${quotes[d.id]}"` : FROM[d.source]}${d.testable ? "" : ", no investment here catches it"}` : why(d.id) || d.why}</small></td></tr>)}</tbody>
      </table></div>
    </section>
  );
}

export function Records({ s, csv, run }: { s: Sample; csv: string | null; run: Run }) {
  const [text, setText] = useState(csv ?? s.csv);
  const [said, setSaid] = useState("");
  const [busy, setBusy] = useState(false);
  async function use() {
    if (new Blob([text]).size > 1_000_000) return setSaid("The records are larger than 1 MB. Use a shorter period.");
    setBusy(true);
    const fault = await run({ csv: text, causes: {}, quotes: {}, mine: null }, true);
    setBusy(false);
    if (fault) setSaid(fault); else go("plan");
  }
  async function open(f?: File) {
    if (!f) return;
    if (f.size > 1_000_000) return setSaid("The file is larger than 1 MB.");
    setText(await f.text()); setSaid("");
  }
  function save() {
    const url = URL.createObjectURL(new Blob([text], { type: "text/csv" }));
    Object.assign(document.createElement("a"), { href: url, download: "changes.csv" }).click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  return (
    <section>
      <h1>The changes behind the plan</h1>
      <p>One line per merged change. Edit a line, paste your own export or open a CSV file. An area is any name you use, up to 8 of them. A new area starts with a limit of 1 major defect.</p>
      <textarea aria-label="Change records" spellCheck={false} wrap="off" value={text} onChange={(e) => { setText(e.target.value); setSaid(""); }} />
      <div className="row"><button className="main" onClick={use} disabled={busy}>Plan with these records</button><button onClick={save}>Download changes.csv</button>
        <label className="upload">Open a CSV file<input type="file" accept=".csv,.txt" onChange={(e) => { open(e.target.files?.[0]); e.target.value = ""; }} /></label></div>
      {said && <p className="error" role="alert">{said}</p>}
      <div className="panel"><h2>Columns</h2><ul>
        <li><b>author</b> is ai or person, <b>risk</b> is low or high.</li>
        <li><b>review_hours</b>, <b>manual_test_hours</b> and <b>release_wait_hours</b> are waiting time. <b>ci_hours</b> is one clean pipeline run, <b>reruns</b> the runs repeated for flaky tests.</li>
        <li><b>affected_share</b> is the share of tests the change touches, from 0 to 1.</li>
        <li><b>defect</b> is none, minor or major. <b>found_by</b> is review, manual or customer. <b>cause</b> may be empty, then the <b>note</b> is read.</li>
      </ul></div>
    </section>
  );
}
