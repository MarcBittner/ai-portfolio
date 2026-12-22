import { useState } from "react";
import { api } from "./api";
import { dec, num, type Row, shortName } from "./model";
import { Badge } from "./parts";

type Result = { info: { rows: number; used: number; split: string }; map: { types: Row[]; counts: Record<string, number>; later_cases: number } };

export default function OwnFile() {
  const [out, setOut] = useState<Result | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [name, setName] = useState("");

  const send = (file: File | Blob, label: string) => {
    const body = new FormData();
    body.append("file", file, "export.csv");
    setBusy(true);
    setError("");
    setOut(null);
    setName(label);
    api<Result>("/api/upload", { method: "POST", body })
      .then(setOut)
      .catch((e: Error) => setError(e.message))
      .finally(() => setBusy(false));
  };

  return (
    <>
      <section className="hero">
        <h1>Run it on your own export</h1>
        <p className="lead">A CSV of past decisions. It is scored in memory with keyword rules and then forgotten. No model sees it.</p>
      </section>
      <section className="panel">
        <h2>The columns</h2>
        <div className="scroll">
          <table className="narrow">
            <tbody>
              <tr><th><code>case_type</code></th><td>The kind of case. One verdict per kind.</td></tr>
              <tr><th><code>decision</code></th><td>approve, deny, paid, refused and similar words.</td></tr>
              <tr><th><code>facts</code></th><td>What was known before the decision. Not the reason written afterwards: that names the answer.</td></tr>
              <tr><th><code>decided_at</code></th><td>Optional. With it, the newest quarter is held back to test.</td></tr>
              <tr><th>others</th><td>Columns with 30 values or fewer are used as case attributes.</td></tr>
            </tbody>
          </table>
        </div>
        <div className="actions">
          <label className="file">
            Choose a CSV (up to 5 MB)
            <input type="file" accept=".csv,text/csv" onChange={(e) => e.target.files?.[0] && send(e.target.files[0], e.target.files[0].name)} />
          </label>
          <button onClick={() => fetch("/api/sample.csv").then((r) => r.blob()).then((b) => send(b, "a generated warranty export"))}>Try a generated warranty export</button>
          <a href="/api/sample.csv">Download it</a>
        </div>
        {busy && <p className="muted">Finding rules and testing them.</p>}
        {error && <p className="error">{error}</p>}
      </section>
      {out && (
        <section className="panel" role="status">
          {name.startsWith("a generated") && <p className="generated">Generated data. Invented products and decisions, to show the tool runs on a second kind of work.</p>}
          <h2>Result for {name}</h2>
          <p>{num(out.info.used)} of {num(out.info.rows)} rows used; {out.info.split}.</p>
          <div className="scroll">
            <table>
              <thead>
                <tr><th>Kind</th><th>Verdict</th><th className="r">Later cases</th><th className="r">Approved</th><th className="r">Wrong</th><th className="r">Floor</th><th>Why</th></tr>
              </thead>
              <tbody>
                {out.map.types.map((r) => (
                  <tr key={r.type}>
                    <td>{shortName(r.type)}</td>
                    <td><Badge v={r.verdict} /></td>
                    <td className="r">{num(r.later_cases)}</td>
                    <td className="r">{num(r.covered)}</td>
                    <td className="r">{r.errors}</td>
                    <td className="r">{r.covered ? dec(r.floor) : "n/a"}</td>
                    <td className="why">{r.why}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </>
  );
}
