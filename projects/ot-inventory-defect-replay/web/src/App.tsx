import { useEffect, useState } from "react";
import { Catalog, Replay, Report, Suite, call } from "./api";
import { outcome } from "./view";

export function App() {
  const [catalog, setCatalog] = useState<Catalog>();
  const [ticket, setTicket] = useState("FED-1041");
  const [fixes, setFixes] = useState<string[]>([]);
  const [run, setRun] = useState<Replay>();
  const [suite, setSuite] = useState<Suite>();
  const [report, setReport] = useState<Report>();
  const [redact, setRedact] = useState(true);
  const [error, setError] = useState("");

  const guard = <T,>(work: Promise<T>, done: (value: T) => void) =>
    work.then((value) => { setError(""); done(value); }, (e: Error) => setError(e.message));

  useEffect(() => { guard(call<Catalog>("/api/tickets"), setCatalog); }, []);

  const pick = (id: string) => { setTicket(id); setFixes([]); setRun(undefined); setSuite(undefined); setReport(undefined); };
  const toggle = (id: string) => { setFixes(fixes.includes(id) ? fixes.filter((f) => f !== id) : [...fixes, id]); setSuite(undefined); setReport(undefined); };
  const replay = (chosen: string[]) => guard(call<Replay>("/api/replay", { ticket, fixes: chosen }), setRun);
  const exportReport = (hide: boolean) => guard(call<Report>("/api/report", { ticket, fixes, redact: hide }), setReport);

  const failed = run?.checks.filter((c) => !c.passed) ?? [];
  const current = catalog?.tickets.find((t) => t.id === ticket);

  return (
    <main>
      <header>
        <h1>Replay a field defect in staging</h1>
        <p>A federal site reports that its OT asset inventory is wrong. Replay the captured traffic, find the delivery where it
          goes wrong, prove the fix, and send R&amp;D a report without the customer's identifiers. All data is invented.</p>
      </header>
      {error && <p className="bad" role="alert">{error}</p>}

      <section>
        <h2>1. Pick a ticket</h2>
        <div className="tickets">
          {catalog?.tickets.map((t) => (
            <button key={t.id} className={t.id === ticket ? "ticket on" : "ticket"} onClick={() => pick(t.id)}>
              <strong>{t.id}</strong> {t.title}
            </button>
          ))}
        </div>
        {current && <p>{current.report} <em>Expected: {current.expected}</em></p>}
        <button className="primary" onClick={() => { setFixes([]); replay([]); }}>Reproduce on current build</button>
      </section>

      {run && (
        <section>
          <h2>2. What happened</h2>
          <p className={failed.length ? "bad banner" : "good banner"}>
            {outcome(failed.length, run.first_divergence)} {run.fixes.length ? "(with the candidate fix)" : "(current build)"}
          </p>
          <div className="scroll">
            <table>
              <thead><tr><th>#</th><th>Device</th><th>Consumer log</th></tr></thead>
              <tbody>
                {run.steps.map((s) => (
                  <tr key={s.seq} className={s.seq === run.first_divergence ? "first" : s.broken.length ? "after" : ""}>
                    <td>{s.seq}</td><td>{s.event.hostname ?? "broker"}</td><td><code>{s.log}</code></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {run.checks.map((c) => (
            <div key={c.id} className="check">
              <p className={c.passed ? "good" : "bad"}>{c.passed ? "Pass" : "Fail"}: {c.name}</p>
              {!c.passed && (
                <>
                  <pre>{c.sql}</pre>
                  <div className="scroll">
                    <table>
                      <thead><tr>{Object.keys(c.rows[0]).map((k) => <th key={k}>{k}</th>)}</tr></thead>
                      <tbody>{c.rows.map((r, i) => <tr key={i}>{Object.values(r).map((v, j) => <td key={j}>{v}</td>)}</tr>)}</tbody>
                    </table>
                  </div>
                </>
              )}
            </div>
          ))}
          <h3>Inventory after the replay: {run.assets.length} records, {run.alerts.length} alerts</h3>
          <div className="scroll">
            <table>
              <thead><tr><th>Device</th><th>Site</th><th>MAC</th><th>IP</th><th>Firmware</th></tr></thead>
              <tbody>{run.assets.map((a) => <tr key={a.key}><td>{a.hostname}</td><td>{a.site}</td><td>{a.mac}</td><td>{a.ip}</td><td>{a.firmware || "-"}</td></tr>)}</tbody>
            </table>
          </div>
        </section>
      )}

      {run && catalog && (
        <section>
          <h2>3. Try a fix</h2>
          {Object.entries(catalog.fixes).map(([id, label]) => (
            <label key={id}><input type="checkbox" checked={fixes.includes(id)} onChange={() => toggle(id)} /> {label}</label>
          ))}
          <div className="actions">
            <button className="primary" onClick={() => replay(fixes)}>Replay with fix</button>
            <button onClick={() => guard(call<Suite>("/api/validate", { fixes }), setSuite)}>Validate against all captures</button>
          </div>
          {suite && (
            <div className="scroll">
              <table>
                <thead><tr><th>Capture</th><th>Result</th><th>Failed checks</th></tr></thead>
                <tbody>{suite.rows.map((r) => (
                  <tr key={r.ticket}><td>{r.ticket} {r.title}</td><td className={r.passed ? "good" : "bad"}>{r.passed ? "Pass" : "Fail"}</td><td>{r.failed.join(", ") || "-"}</td></tr>
                ))}</tbody>
              </table>
            </div>
          )}
        </section>
      )}

      {run && (
        <section>
          <h2>4. Report for R&amp;D</h2>
          <label><input type="checkbox" checked={redact} onChange={() => { setRedact(!redact); if (report) exportReport(!redact); }} /> Remove customer identifiers</label>
          <button className="primary" onClick={() => exportReport(redact)}>Build bug report</button>
          {report && (
            <>
              <p className={report.identifiers_in_report ? "bad" : "good"}>
                {report.identifiers_in_report} of {report.identifiers_total} customer identifiers appear in this report
              </p>
              <pre className="report">{report.markdown}</pre>
            </>
          )}
        </section>
      )}
    </main>
  );
}
