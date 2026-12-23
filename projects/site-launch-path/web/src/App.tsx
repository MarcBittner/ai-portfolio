import { useCallback, useEffect, useState } from "react";
import { call } from "./api";
import { SiteDetail } from "./SiteDetail";
import type { Portfolio, Site } from "./types";
import { counts, slip } from "./view";

export function App() {
  const [portfolio, setPortfolio] = useState<Portfolio>();
  const [site, setSite] = useState<Site>();
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    try {
      setPortfolio(await call<Portfolio>("/api/portfolio"));
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);
  const open = async (code: string) => setSite(await call<Site>(`/api/sites/${code}`));
  useEffect(() => void refresh(), [refresh]);

  const totals = portfolio && counts(portfolio.sites);

  return (
    <main>
      <header>
        <div>
          <h1>Site launch path</h1>
          <p>Takes each new drone delivery site from lease to first flight: what date it will really go live, what is holding that date, and who has to act.</p>
        </div>
        <button className="quiet" onClick={async () => { await call("/api/reset", undefined, "POST"); setSite(undefined); setError(""); refresh(); }}>
          Reset sample data
        </button>
      </header>
      {error && <p role="alert">{error}</p>}
      {!portfolio || !totals ? <p>Loading the sites…</p> : (
        <>
          <p className="headline"><b>{totals.late}</b> of {portfolio.sites.length} sites will miss their target date. <b>{totals.blocked}</b> blocked.</p>
          <div className="scroll">
            <table className="sites">
              <thead><tr><th>Site</th><th>Stage</th><th>Target</th><th>Forecast live</th><th>Holding the date</th></tr></thead>
              <tbody>
                {portfolio.sites.map((s) => (
                  <tr key={s.code} className={s.code === site?.code ? "selected" : ""}>
                    <td><button className="link" onClick={() => open(s.code)}>{s.code} {s.name}</button></td>
                    <td>{s.stage}</td>
                    <td>{s.target}</td>
                    <td>{s.forecast}<br /><span className={`badge ${s.risk}`}>{slip(s.days_late)}</span></td>
                    <td>{s.holding ? <>{s.holding.title}<br /><small>{s.holding.team}{s.holding.blocked && `: ${s.holding.blocked}`}</small></> : "Live"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {!site && <p className="hint">Pick a site to see its plan and send it a permit or factory update.</p>}
          {site && <SiteDetail key={site.code} site={site} today={portfolio.today} stages={portfolio.stages} onChange={(s) => { setSite(s); refresh(); }} />}
        </>
      )}
      <footer>
        Sites, teams and dates are invented. Python FastAPI, PostgreSQL, React and TypeScript. <a href="/docs">API reference</a>
      </footer>
    </main>
  );
}
