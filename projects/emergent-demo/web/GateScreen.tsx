import { audit, budgetRows, type Group } from "./core/audit";
import { buildReport } from "./core/report";
import { isPublishedTree, useWorkbench } from "./store";

const GROUPS: Group[] = ["Accessibility", "Performance", "Design tokens"];

export function exportReport() {
  const { page, metrics, versions } = useWorkbench.getState();
  const report = buildReport(`Sign-up app (current v${versions[0]?.v})`, page, metrics);
  if (typeof URL.createObjectURL !== "function") return report;
  const url = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2)], { type: "application/json" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = "publish-report.json";
  a.click();
  URL.revokeObjectURL(url);
  return report;
}

export function GateScreen() {
  const { page, metrics, versions, streaming, fix, publish } = useWorkbench();
  const findings = audit(page, metrics);
  const same = isPublishedTree(page, versions);
  const rows = budgetRows(page, metrics);
  const report = buildReport(`Sign-up app (current v${versions[0]?.v})`, page, metrics);
  const status = findings.length
    ? `Publish is blocked: ${findings.length} finding${findings.length > 1 ? "s" : ""} to fix.`
    : same
      ? `Gate clean. This tree is already published as v${versions[0]?.v}.`
      : "Gate clean. Publish is enabled.";

  return (
    <div className="stack" data-t="gate">
      <section className="panel">
        <h2>Publish gate</h2>
        <p className="muted">Every build is checked by tested code before it can go live. Each finding with an automatic fix applies it as an ordinary registry operation.</p>
        {GROUPS.map((g) => {
          const list = findings.filter((f) => f.group === g);
          return (
            <div key={g}>
              <h3>{g}</h3>
              <ul className="findings">
                {list.length === 0 && <li className="ok">No findings.</li>}
                {list.map((f, i) => (
                  <li key={`${f.rule}-${f.nodeId}-${i}`} data-rule={f.rule}>
                    <b>{f.rule}</b> on {f.nodeId}: {f.message}
                    {f.fix ? <button data-fix={f.rule} onClick={() => fix(f.fix!)}>Apply fix</button> : <span className="muted"> (no automatic fix)</span>}
                  </li>
                ))}
              </ul>
            </div>
          );
        })}
        <h3>Performance budget</h3>
        <table className="stat">
          <caption className="sr">Budgets, measured values and limits</caption>
          <thead>
            <tr><th scope="col">Check</th><th scope="col">Measured</th><th scope="col">Limit</th><th scope="col">Result</th></tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id} data-budget={r.id}>
                <td>{r.label}</td>
                <td>{r.value}</td>
                <td>{r.limit}</td>
                <td>{r.pass === null ? "pending" : r.pass ? "pass" : "fail"}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="row">
          <button id="publish" className="go" disabled={findings.length > 0 || same || streaming} onClick={publish}>Publish</button>
          <button id="export" onClick={() => exportReport()}>Export report (JSON)</button>
          <span role="status" data-testid="gate-status">{status}</span>
        </div>
        <details>
          <summary>Report preview</summary>
          <pre className="code" tabIndex={0} data-testid="report">{JSON.stringify(report, null, 2)}</pre>
        </details>
      </section>
    </div>
  );
}
