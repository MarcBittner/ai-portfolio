import { useCallback, useEffect, useState } from "react";
import { api, type Case, type Metrics, type ScanReport, type ScanState, type Token } from "./api.ts";

type Tab = "start" | "alerts" | "scan" | "ops";
const WHO: Record<Token, string> = { "demo-alice": "Alice (member)", "demo-bob": "Bob (member)", "demo-analyst": "Analyst" };

export function App() {
  const [who, setWho] = useState<Token>("demo-alice");
  const [tab, setTab] = useState<Tab>("start");
  const [cases, setCases] = useState<Case[]>([]);
  const [report, setReport] = useState<ScanReport | null>(null);
  const [state, setState] = useState<ScanState | null>(null);
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);

  const refresh = useCallback(async () => {
    setCases((await api<Case[]>(who, "GET", "/api/cases")).data);
    if (who === "demo-analyst") {
      setState((await api<ScanState>(who, "GET", "/api/scan/state")).data);
      setMetrics((await api<Metrics>(who, "GET", "/api/metrics")).data);
    }
  }, [who]);

  useEffect(() => {
    void refresh();
    const t = setInterval(() => void refresh(), 1500);
    return () => clearInterval(t);
  }, [refresh]);

  const scan = async (fresh: boolean) => {
    setBusy(true);
    const r = await api<ScanReport & { error?: string }>(who, "POST", "/api/scan", { memberId: who === "demo-bob" ? "bob-cfo" : "alice-ceo", fresh });
    setBusy(false);
    if (r.status !== 200) return setNote(r.data.error ?? `refused (${r.status})`);
    setReport(r.data);
    setNote(r.data.cached ? "Served from cache: no new broker calls were made." : "Fresh scan: five sources checked, three at a time.");
    void refresh();
  };

  const broker = async (name: string, action: "fail" | "recover") => {
    await api(who, "POST", `/api/brokers/${name}/${action}`);
    setNote(`${name} ${action === "fail" ? "now fails" : "recovered"}`);
    void refresh();
  };

  const tabs: Tab[] = ["start", "alerts", "scan", ...(who === "demo-analyst" ? (["ops"] as Tab[]) : [])];
  return (
    <div className="phone">
      <header>
        <h1>Member protection</h1>
        <label>Signed in as <select value={who} onChange={(e) => { setWho(e.target.value as Token); setTab("start"); setReport(null); setNote(""); }}>
          {(Object.keys(WHO) as Token[]).map((k) => <option key={k} value={k}>{WHO[k]}</option>)}
        </select></label>
      </header>
      <main>
        {tab === "start" && (
          <section>
            <h2>What this does</h2>
            <p>An executive's personal data turns up on people-search sites. This service checks the sources for them, opens one case per real exposure, and shows it in a phone-sized member app. Cases are masked: the app never holds the raw address or email.</p>
            <ol>
              <li>Open <b>Scan</b> and press <b>Scan my exposure</b>.</li>
              <li>Press it again: the answer comes from cache.</li>
              <li>Open <b>Alerts</b>: one case per listing.</li>
              <li>Switch to <b>Analyst</b>, break a source in <b>Ops</b>, then scan as a member: the other sources still answer.</li>
            </ol>
            <button className="primary" onClick={() => setTab("scan")}>Start with the scan</button>
          </section>
        )}
        {tab === "scan" && (
          <section>
            <h2>Exposure scan</h2>
            <button className="primary" disabled={busy} onClick={() => void scan(false)}>Scan my exposure</button>
            <button disabled={busy} onClick={() => void scan(true)}>Force fresh scan</button>
            <p className="note" role="status">{note}</p>
            {report && <ul className="list">{report.results.map((r) => (
              <li key={r.source}><span className={`pill ${r.status}`}>{r.status}</span> <b>{r.source}</b><br /><small>{r.detail}</small></li>
            ))}</ul>}
          </section>
        )}
        {tab === "alerts" && (
          <section>
            <h2>Alerts ({cases.length})</h2>
            {cases.length === 0 && <p>No cases yet. Run a scan first.</p>}
            <ul className="list">{cases.map((c) => (
              <li key={c.id}><span className={`pill ${c.severity}`}>{c.severity}</span> <b>{c.kind.replace(/_/g, " ")}</b> <small>score {c.score}</small><br />
                <code>{c.masked_value}</code><br /><small>{c.reasons.join("; ")}</small></li>
            ))}</ul>
          </section>
        )}
        {tab === "ops" && (
          <section>
            <h2>Operations</h2>
            {state && <p>Scan runs: <b>{state.runs}</b> · peak concurrency: <b>{state.peakConcurrency}</b></p>}
            {metrics && <p>Events done {metrics.done} · cases {metrics.cases} · dead {metrics.dead}</p>}
            <ul className="list">{state && Object.entries(state.breakers).map(([name, open]) => (
              <li key={name}><b>{name}</b> <span className={`pill ${open ? "failed" : "clear"}`}>{open ? "circuit open" : "closed"}</span>
                <button onClick={() => void broker(name, "fail")}>Make it fail</button>
                <button onClick={() => void broker(name, "recover")}>Recover</button></li>
            ))}</ul>
            <p className="note" role="status">{note}</p>
            <p><small>A source that fails twice is skipped for 30 seconds so one bad upstream cannot slow every scan.</small></p>
          </section>
        )}
      </main>
      <nav>{tabs.map((t) => <button key={t} className={tab === t ? "on" : ""} onClick={() => setTab(t)}>{t[0]!.toUpperCase() + t.slice(1)}</button>)}</nav>
    </div>
  );
}
