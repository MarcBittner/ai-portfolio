import { useState } from "react";
import { call } from "./api";
import type { ExtractResult } from "./types";
import { stateNames } from "./view";

const sample = {
  columns: "credits SMALLINT, amount DECIMAL(7,2), note CHAR(20)",
  oldRows: "key,version,credits,amount,note\n1001,4,12,1600.00,\n1002,2,12,925.00,\n1003,7,9,975.00,\n1004,3,12,2050.00,\n",
  newRows: "key,version,credits,amount,note\n1001,4,12,1600.00,\n1002,3,0,0.00,Left 12 October\n1003,8,7.5,812.50,\n1004,3,12,2150.00,\n",
};

const total = (v: number) => v.toLocaleString("en-US", { minimumFractionDigits: 2 });

export function ExtractPanel() {
  const [columns, setColumns] = useState(sample.columns);
  const [oldRows, setOldRows] = useState(sample.oldRows);
  const [newRows, setNewRows] = useState(sample.newRows);
  const [result, setResult] = useState<ExtractResult | null>(null);
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);

  const check = async () => {
    setBusy(true);
    setProblem("");
    setResult(null);
    try {
      setResult(await call<ExtractResult>("POST", "/api/extract-check", { columns, oldRows, newRows }));
    } catch (e) {
      setProblem((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const edit = (set: (v: string) => void) => (v: string) => { set(v); setResult(null); setProblem(""); };

  const box = (label: string, value: string, set: (v: string) => void) => (
    <div className="box">
      <label>{label}<textarea rows={6} spellCheck={false} value={value} onChange={(e) => set(e.target.value)} /></label>
      <label className="file">or open a CSV file<input type="file" accept=".csv,text/csv,text/plain" onChange={async (e) => { const f = e.target.files?.[0]; if (f) set(await f.text()); }} /></label>
    </div>
  );

  return (
    <section className="extract">
      <h2>Could your own slice go back?</h2>
      <p>
        Paste the same rows from both sides of a slice the new service already owns. The rows are compared by version and value, and each new value is tried against the DB2 column it would return to. Nothing is stored.
      </p>
      <form onSubmit={(e) => { e.preventDefault(); void check(); }}>
        <label className="full">Columns of the old table<input value={columns} spellCheck={false} onChange={(e) => edit(setColumns)(e.target.value)} /></label>
        {box("Old table rows (CSV with key and version)", oldRows, edit(setOldRows))}
        {box("New table rows (CSV with key and version)", newRows, edit(setNewRows))}
        <button disabled={busy}>Check my rows</button>
      </form>
      {problem && <p className="problem" role="alert">{problem}</p>}
      {result && (
        <div className="result" role="status">
          <p className={result.open ? "stamp good" : "stamp bad"}>{result.open ? "Way back is open" : "Way back is closed"}</p>
          <p>
            {result.inStep} of {result.rows} rows are in step.
            {result.moneyColumn && result.oldTotal !== null && result.newTotal !== null && ` Total ${result.moneyColumn}: ${total(result.oldTotal)} in the old table, ${total(result.newTotal)} in the new one.`}
          </p>
          {result.rows - result.inStep > result.findings.length && <p>The first {result.findings.length} rows that are not in step are shown.</p>}
          {result.findings.length > 0 && (
            <div className="scroll">
              <table>
                <thead><tr><th>Key</th><th>State</th><th>Why</th></tr></thead>
                <tbody>{result.findings.map((f) => <tr key={f.key}><td>{f.key}</td><td><strong>{stateNames[f.state]}</strong></td><td>{f.detail}</td></tr>)}</tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
