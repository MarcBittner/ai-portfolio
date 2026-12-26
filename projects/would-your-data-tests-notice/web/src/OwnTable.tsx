import { useState } from "react";
import { call, saying, type Own } from "./api";
import { STATE } from "./Mistakes";
import { many, number, time } from "./words";

const CSV = `case_no,office,zip,amount,paid_on
C101,North,01234,410,2027-01-02
C102,North,01235,385,2027-01-03
C103,North,01236,520,2027-01-03
C104,South,01237,295,2027-01-01
C105,South,01238,610,2027-01-02
C106,East,01239,440,2027-01-03
C107,East,01240,475,2027-01-04
C108,East,01240,530,2027-01-04
`;
const TESTS = `models:
  - name: my_table
    columns:
      - name: case_no
        data_tests: [not_null, unique]
      - name: amount
        data_tests: [not_null]
`;

export default function OwnTable() {
  const [csv, setCsv] = useState("");
  const [tests, setTests] = useState("");
  const [figure, setFigure] = useState<string | null>(null);
  const [group, setGroup] = useState<string | null>(null);
  const [got, setGot] = useState<Own | null>(null);
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);

  const go = async (x: { tests?: string; figure?: string | null; group?: string | null; csv?: string } = {}) => {
    setBusy(true); setProblem("");
    try { setGot(await call<Own>("/api/table", { csv, tests, figure, group, ...x })); } catch (e) { setGot(null); setProblem(saying(e)); } finally { setBusy(false); }
  };
  const load = async (f?: File) => {
    if (!f) return;
    if (f.size > 400_000) { setProblem("The file is larger than 400 kB. A part of it is enough."); return; }
    setCsv(await f.text()); setFigure(null); setGroup(null); setGot(null);
  };
  return <section>
    <h2>Your own table</h2>
    <p>Paste a CSV with a header line, at most 5,000 rows, and the tests you have for it. The table is called <code>my_table</code>. It is read in memory and dropped after the answer.</p>
    <div className="files">
      <label>CSV<textarea rows={12} spellCheck={false} value={csv} onChange={(e) => { setCsv(e.target.value); setFigure(null); setGroup(null); }} /></label>
      <label>Tests, as in schema.yml<textarea rows={12} spellCheck={false} value={tests} onChange={(e) => setTests(e.target.value)} /></label>
    </div>
    <div className="row"><button className="go" disabled={busy || !csv.trim()} onClick={() => void go()}>{busy ? "Planting and running" : "Plant the mistakes"}</button>
      <button onClick={() => { setCsv(CSV); setTests(TESTS); setFigure(null); setGroup(null); setGot(null); setProblem(""); }}>Fill in an example</button>
      <label className="file">Load a CSV file<input type="file" accept=".csv,text/csv,text/plain" onChange={(e) => { void load(e.target.files?.[0]); e.target.value = ""; }} /></label></div>
    {problem && <p className="problem" role="alert">{problem}</p>}
    {got && <>
      <h2 role="status">{got.reach === 0 ? "Nothing gets through" : `${got.reach} of ${got.faults.length} mistakes get through`} <small>{many(got.tests, "test")} ran</small></h2>
      <div className="row">
        <label>The figure that matters<select value={got.figure ?? ""} onChange={(e) => { const v = e.target.value; setFigure(v); void go({ figure: v }); }}>{got.figure === null && <option value="">number of rows</option>}{got.numbers.map((n) => <option key={n} value={n}>sum of {n}</option>)}</select></label>
        <label>Split by<select value={got.group} onChange={(e) => { const v = e.target.value; setGroup(v); void go({ group: v }); }}>{got.texts.map((n) => <option key={n}>{n}</option>)}</select></label>
      </div>
      {got.red.length > 0 && <p className="hot">Red on your table as it is: {got.red.join("; ")}.</p>}
      {got.skipped.length > 0 && <p>Not run here: {got.skipped.join("; ")}.</p>}
      <ul className="mistakes still">{got.faults.map((f) => <li key={f.id} className={f.state}><div><span className={"mark " + f.state}>{STATE[f.state]}</span><span className="title">{f.title}</span>
        <span className="figure">{f.off === 0 ? "figure unchanged" : f.right !== f.wrong ? <>{number(f.right)} reads <b>{number(f.wrong)}</b></> : <>{f.rows[0].group}: {number(f.rows[0].right)} reads <b>{number(f.rows[0].wrong)}</b></>}</span>
        <span className="seen">{f.by.length > 0 ? f.by.join("; ") : f.silent ? "no kind of test here sees it" : f.state === "missed" ? "a test below would stop it" : ""}</span></div></li>)}</ul>
      {got.add.length > 0 && <><h2>Tests to add</h2><ul>{got.add.map((t) => <li key={t.label}><code>{t.label}</code>, {time(t.minutes)}</li>)}</ul>
        <p>They are drawn from this one file, so check the limits against a few older ones before you rely on them.</p><pre>{got.yaml}</pre>
        <button className="go" disabled={busy} onClick={() => { setTests(got.yaml); void go({ tests: got.yaml }); }}>Use this file and run again</button></>}
    </>}
  </section>;
}
