import { useEffect, useState } from "react";
import { call, type LoadReport } from "./api";

export function Load({ load }: { load: number }) {
  const [data, setData] = useState<LoadReport>();
  const [error, setError] = useState("");

  useEffect(() => {
    let live = true;
    call<LoadReport>(`/api/load/${load}`)
      .then((d) => live && (setData(d), setError("")))
      .catch((e: Error) => live && setError(e.message));
    return () => { live = false; };
  }, [load]);

  if (error) return <p className="alert">{error}</p>;
  if (!data) return <p>Loading...</p>;
  return (
    <>
      <h2>Web hits: received against loaded</h2>
      <div className="scroll"><table>
        <thead><tr><th>Load</th><th>Received</th><th>Loaded</th><th>Set aside</th><th>Replayed, ignored</th></tr></thead>
        <tbody>{data.reconciliation.map((r) => (
          <tr key={r.load_at}><td>{r.load_at}</td><td>{r.received}</td><td>{r.loaded}</td><td>{r.rejected}</td><td>{r.replayed}</td></tr>
        ))}</tbody>
      </table></div>

      <h2>Rows set aside</h2>
      {data.rejected.length === 0 ? <p>None. Press "Run tonight's load" to see a file with faults.</p> : (
        <div className="scroll"><table>
          <thead><tr><th>Hit</th><th>Visitor</th><th>Time</th><th>Page</th><th>Reason</th></tr></thead>
          <tbody>{data.rejected.map((r) => (
            <tr key={r.hit_id}><td>{r.hit_id}</td><td>{r.visitor_id ?? ""}</td><td>{r.hit_at}</td><td>{r.page}</td><td>{r.reason}</td></tr>
          ))}</tbody>
        </table></div>
      )}

      <h2>dbt tests for this load</h2>
      <div className="scroll"><table>
        <thead><tr><th>Test</th><th>Result</th><th>Rows</th></tr></thead>
        <tbody>{data.checks.map((c) => (
          <tr key={c.name}><td>{c.name}</td><td className={c.status === "pass" ? "ok" : "bad"}>{c.status}</td><td>{c.rows}</td></tr>
        ))}</tbody>
      </table></div>
    </>
  );
}
