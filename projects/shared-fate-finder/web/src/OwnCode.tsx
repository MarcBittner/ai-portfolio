import { useState } from "react";
import { send } from "./api";
import { FindingItem, Plans, Predicted, Prose, Terraform } from "./parts";
import type { Check, Sample } from "./types";
import { percent } from "./view";

const asBase64 = (file: File) =>
  new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",")[1] ?? "");
    reader.onerror = () => reject(new Error("The file could not be read."));
    reader.readAsDataURL(file);
  });

export function OwnCode({ sample }: { sample: Sample }) {
  const [text, setText] = useState(sample.example);
  const [zip, setZip] = useState<File | null>(null);
  const [csv, setCsv] = useState<File | null>(null);
  const [processes, setProcesses] = useState(4);
  const [pool, setPool] = useState(5);
  const [limit, setLimit] = useState(100);
  const [answer, setAnswer] = useState<Check | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [picked, setPicked] = useState(0);

  async function run() {
    setBusy(true);
    setError("");
    setAnswer(null);
    try {
      if (zip && zip.size > 5_000_000) throw new Error("The zip is larger than 5 MB. Send only the Python files.");
      setAnswer(await send<Check>("scan", {
        files: zip ? [] : [{ name: "main.py", text }], zip: zip ? await asBase64(zip) : "",
        traffic: csv ? await csv.text() : "", processes, pool, db_limit: limit,
      }));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  const scan = answer?.scan;
  const gaps = scan ? [...scan.unfollowed.map((u) => `${u.file}:${u.line} ${u.call}: ${u.why}`), ...scan.skipped.map((u) => `${u.file}:${u.line} ${u.why}`)] : [];
  const left = answer && scan ? [...scan.unreadable.map((u) => `${u.file}:${u.line} ${u.why}`), ...(answer.refused ?? []).map((u) => `${u.file}: ${u.why}`)] : [];
  return (
    <section>
      <h2>Check your own code</h2>
      <p>Paste one file, or choose a zip of the service. It is read as text in a separate process, never imported or run, and never stored. The box starts with an example that has two faulty lines.</p>
      <textarea aria-label="Python code" value={text} onChange={(e) => setText(e.target.value)} disabled={!!zip} spellCheck={false} rows={14} />
      <div className="fields">
        <label>Zip of the service (optional)<input key={picked} type="file" accept=".zip" onChange={(e) => setZip(e.target.files?.[0] ?? null)} /></label>
        <label>CSV: method,path,requests per minute (optional)<input type="file" accept=".csv,text/csv" onChange={(e) => setCsv(e.target.files?.[0] ?? null)} /></label>
        <label>Processes<input type="number" min={1} max={40} value={processes} onChange={(e) => setProcesses(+e.target.value)} /></label>
        <label>Connections per process<input type="number" min={1} max={100} value={pool} onChange={(e) => setPool(+e.target.value)} /></label>
        <label>Connection limit of the database<input type="number" min={1} max={10000} value={limit} onChange={(e) => setLimit(+e.target.value)} /></label>
      </div>
      {zip && <p>The zip is read, not the text in the box. <button className="link" onClick={() => { setZip(null); setPicked(picked + 1); }}>Read the text instead</button></p>}
      <button className="primary" disabled={busy} onClick={run} data-tour="read">{busy ? "Reading…" : "Read this code"}</button>
      {error && <p className="error" role="alert">{error}</p>}
      {answer && scan && (
        <div className="answer">
          <p className="lead"><b>{percent(scan.share_followed)}</b> of the calls inside the project were followed. {scan.routes.length} routes, {scan.findings.length} findings.</p>
          {gaps.length > 0 && <details open={gaps.length < 6}><summary>Could not follow ({gaps.length})</summary><ul>{gaps.map((g) => <li key={g}>{g}</li>)}</ul></details>}
          {left.length > 0 && <details open><summary>Could not read or left out ({left.length})</summary><ul>{left.map((g) => <li key={g}>{g}</li>)}</ul></details>}
          {scan.unjudged.length > 0 && <p className="quiet">Calls into these libraries were not judged: {scan.unjudged.join(", ")}.</p>}
          {scan.middleware.length > 0 && <p className="quiet">Middleware is not read: {scan.middleware.map((m) => m.name).join(", ")}.</p>}
          <h3>Findings</h3>
          {scan.findings.length ? <ul className="findings">{scan.findings.map((f) => <FindingItem key={f.rule + f.file + f.line + f.callee} finding={f} rules={answer.rules} />)}</ul> : <p>No finding. That covers only the calls that were followed.</p>}
          <h3>Shared fate, read from the code</h3>
          <p>This is a prediction. Nothing was measured, so nothing is coloured.{answer.traffic.assumed && " Every route counts the same, because no traffic file was given."}</p>
          {answer.traffic.ignored.length > 0 && <p className="quiet">Lines of the CSV that fit no route: {answer.traffic.ignored.join("; ")}</p>}
          <Predicted grid={answer.fate.grid} areas={answer.fate.areas} />
          <h3>Slice plan</h3>
          <Plans plan={answer.plan} />
          {answer.terraform && <Terraform text={answer.terraform} />}
        </div>
      )}
      <h3>The same check on every pull request</h3>
      <pre className="source">{"sharedfate scan app/ --baseline sharedfate.json --write-baseline\nsharedfate scan app/ --baseline sharedfate.json --fail-on new"}</pre>
      <p><Prose text="The first line accepts what is there today. The second one fails the build when a change adds a finding, also when a new route reaches an old blocking helper." /></p>
    </section>
  );
}
