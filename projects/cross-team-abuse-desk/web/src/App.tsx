import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import { CampaignView } from "./CampaignView";
import { report, teamsInvolved, type State } from "./model";

const TABS = ["Attacks", "Board report", "Decision log"] as const;

export function App() {
  const [state, setState] = useState<State | null>(null);
  const [tab, setTab] = useState<(typeof TABS)[number]>("Attacks");
  const [open, setOpen] = useState("logins");
  const [round, setRound] = useState(0);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      setState(await api<State>("/api/state"));
      setError("");
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);
  useEffect(() => { void load(); }, [load]);

  async function reset() {
    try {
      await api("/api/reset", {});
      await load();
      setRound((r) => r + 1);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  const campaign = state?.campaigns.find((c) => c.id === open);

  return (
    <main>
      <header>
        <h1>Cross-team abuse desk</h1>
        <p>One attacker, three teams. See what Security, Trust &amp; Safety and Fair Play each hold, contain it, close the weakness and report the risk. All data is invented.</p>
        <nav>
          {TABS.map((t) => <button key={t} className={t === tab ? "tab on" : "tab"} onClick={() => setTab(t)}>{t}</button>)}
          <button className="tab" onClick={reset}>Reset sample data</button>
        </nav>
      </header>
      {error && <p className="error" role="alert">{error}</p>}
      {state && tab === "Attacks" && (
        <>
          <div className="cards">
            {state.campaigns.map((c) => (
              <button key={c.id} className={c.id === open ? "card on" : "card"} onClick={() => setOpen(c.id)}>
                <span className={`tag ${c.risk.level}`}>{c.risk.level}</span>
                <b>{c.title}</b>
                <small>Seen by {teamsInvolved(c)} of 3 teams</small>
              </button>
            ))}
          </div>
          {campaign && <CampaignView key={`${campaign.id}-${round}`} campaign={campaign} teams={state.teams} reload={load} />}
        </>
      )}
      {state && tab === "Board report" && (
        <section>
          <h2>Risk register for executives and the Board</h2>
          <div className="scroll">
            <table className="register">
              <thead><tr><th>Residual risk</th><th>What it means for the business</th><th>Owner</th><th>Next</th></tr></thead>
              <tbody>
                {state.campaigns.map((c) => (
                  <tr key={c.id}>
                    <td><span className={`tag ${c.risk.level}`}>{c.risk.level}</span></td>
                    <td className="wide"><b>{c.title}.</b> {c.risk.sentence}</td>
                    <td>{c.owner}</td>
                    <td>{c.risk.next}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <h3>Text for the quarterly pack</h3>
          <textarea readOnly rows={14} value={report(state)} aria-label="Report text" />
        </section>
      )}
      {state && tab === "Decision log" && (
        <section>
          <h2>Decision log</h2>
          {state.decisions.length === 0 ? <p>No decisions yet.</p> : (
            <div className="scroll">
              <table>
                <thead><tr><th>Time (UTC)</th><th>Attack</th><th>Decision</th><th>Reason</th></tr></thead>
                <tbody>
                  {state.decisions.map((d, i) => (
                    <tr key={i}>
                      <td>{d.at}</td>
                      <td>{state.campaigns.find((c) => c.id === d.campaign)?.title}</td>
                      <td>{d.kind === "fix" ? `Fix shipped, limit ${d.value}` : state.campaigns[0].options.find((o) => o.key === d.value)?.label}</td>
                      <td>{d.reason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}
    </main>
  );
}
