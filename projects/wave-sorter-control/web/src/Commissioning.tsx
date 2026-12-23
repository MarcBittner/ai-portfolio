import { useEffect, useState } from "react";
import { call } from "./api";

type Mapping = Record<"Ground" | "Air" | "Freight", string>;
type Result = { name: string; sent: string; expected: string | null; got: string | null; passed: boolean };
type Report = { results: Result[]; passed: number; total: number };

export default function Commissioning() {
  const [drawing, setDrawing] = useState<Mapping | null>(null);
  const [mapping, setMapping] = useState<Mapping | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [telegram, setTelegram] = useState("SCAN|SC01|1|PKG-AIR-001");
  const [answer, setAnswer] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    call<{ drawing: Mapping; loaded: Mapping }>("commissioning")
      .then((s) => { setDrawing(s.drawing); setMapping(s.loaded); })
      .catch((e: Error) => setError(e.message));
  }, []);

  if (!mapping || !drawing) return <p role="status">{error || "Loading site configuration."}</p>;

  const checkout = () =>
    call<Report>("commissioning/checkout", mapping).then((r) => { setReport(r); setError(""); }).catch((e: Error) => setError(e.message));
  const send = () =>
    call<{ command: string | null; reason: string }>("commissioning/telegram", { telegram, mapping })
      .then((r) => setAnswer(`${r.command ?? "No command"} (${r.reason})`))
      .catch((e: Error) => setAnswer(`Rejected: ${e.message}`));

  return (
    <>
      {error && <p className="error" role="alert">{error}</p>}
      <section className="panel">
        <h2>New sorter checkout</h2>
        <p>The controls drawing says Ground to D1, Air to D2, Freight to D3. Check what was loaded before cartons run.</p>
        <div className="row">
          {(Object.keys(mapping) as (keyof Mapping)[]).map((carrier) => (
            <label key={carrier}>{carrier} divert{" "}
              <select value={mapping[carrier]} onChange={(e) => { setMapping({ ...mapping, [carrier]: e.target.value }); setReport(null); }}>
                {["D1", "D2", "D3", "D4"].map((d) => <option key={d}>{d}</option>)}
              </select>
            </label>
          ))}
          <button onClick={checkout}>Run checkout</button>
        </div>
        {report && (
          <>
            <p data-testid="checkout-summary" className={report.passed === report.total ? "good" : "bad"}>
              {report.passed} of {report.total} checks passed.{" "}
              {report.passed === report.total ? "Ready for customer sign-off." : "Fix the divert map and run again."}
            </p>
            <div className="scroll">
              <table>
                <thead><tr><th>Check</th><th>Result</th><th>Telegram sent</th><th>Expected</th><th>Got</th></tr></thead>
                <tbody>
                  {report.results.map((r) => (
                    <tr key={r.name}>
                      <td>{r.name}</td>
                      <td><span className={`tag ${r.passed ? "on-time" : "will-miss"}`}>{r.passed ? "Pass" : "Fail"}</span></td>
                      <td><code>{r.sent}</code></td>
                      <td><code>{r.expected ?? "no command"}</code></td>
                      <td><code>{r.got ?? "no command"}</code></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </section>
      <section className="panel">
        <h2>Send one PLC telegram</h2>
        <div className="row">
          <label className="grow">Telegram <input value={telegram} onChange={(e) => setTelegram(e.target.value)} /></label>
          <button onClick={send}>Send</button>
        </div>
        <p data-testid="answer"><code>{answer}</code></p>
      </section>
    </>
  );
}
