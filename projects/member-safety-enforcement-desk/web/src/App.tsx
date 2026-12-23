import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import { CaseView } from "./CaseView";
import { AuditView, ThresholdView } from "./Views";
import { percent, waiting, type Overview } from "./model";

const TABS = ["Review queue", "Threshold check", "Audit log"] as const;

export function App() {
  const [tab, setTab] = useState<(typeof TABS)[number]>("Review queue");
  const [role, setRole] = useState("support");
  const [data, setData] = useState<Overview | null>(null);
  const [selected, setSelected] = useState(101);
  const [version, setVersion] = useState(0);
  const [error, setError] = useState("");

  const refresh = useCallback(() => {
    api<Overview>("/api/overview").then(setData).catch((e: Error) => setError(e.message));
  }, []);
  useEffect(refresh, [refresh]);

  const reset = async () => {
    await api("/api/reset", {});
    setSelected(101);
    setRole("support");
    setVersion(version + 1);
    refresh();
  };

  return (
    <main>
      <header>
        <div>
          <h1>Member safety enforcement desk</h1>
          <p>Reports and classifier flags from an online chess community. The system may hold, a person decides, and every action can be undone. All members and messages are invented.</p>
        </div>
        <div className="who">
          <label>You are signed in as{" "}
            <select aria-label="Role" value={role} onChange={(e) => setRole(e.target.value)}>
              <option value="support">Support agent</option>
              <option value="specialist">Safety specialist</option>
              <option value="lead">Safety lead</option>
            </select>
          </label>
          <button className="quiet" onClick={reset}>Reset sample data</button>
        </div>
      </header>
      {data && (
        <dl className="stats">
          <div><dt>Open cases</dt><dd>{data.stats.open}</dd></div>
          <div className="urgent"><dt>Child safety waiting</dt><dd>{data.stats.childSafety}</dd></div>
          <div><dt>Automatic holds to confirm</dt><dd>{data.stats.awaiting}</dd></div>
          <div><dt>Actions reversed</dt><dd>{data.stats.reversed} of {data.stats.enforced}</dd></div>
        </dl>
      )}
      <nav>
        {TABS.map((t) => <button key={t} className={t === tab ? "on" : ""} onClick={() => setTab(t)}>{t}</button>)}
      </nav>
      {error && <p className="error">{error}</p>}
      {tab === "Review queue" && data && (
        <div className="split">
          <div className="scroll">
            <table className="queue">
              <thead><tr><th>Case</th><th>Member</th><th>Score</th><th>Waiting</th></tr></thead>
              <tbody>
                {data.cases.map((c) => (
                  <tr key={c.id} className={`${c.id === selected ? "selected" : ""} ${c.status}`}>
                    <td>
                      <button className="link" onClick={() => setSelected(c.id)}>{c.categoryLabel} #{c.id}</button>
                      {c.automaticHold && <span className="tag hold">Held: {c.automaticHold}</span>}
                      {c.outcome && <span className="tag">Closed: {c.outcome}</span>}
                    </td>
                    <td>{c.handle}</td>
                    <td>{percent(c.score)}</td>
                    <td>{waiting(c.waitingMinutes)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <CaseView key={`${selected}-${version}`} id={selected} role={role} onChange={refresh} />
        </div>
      )}
      {tab === "Threshold check" && <ThresholdView />}
      {tab === "Audit log" && <AuditView />}
    </main>
  );
}
