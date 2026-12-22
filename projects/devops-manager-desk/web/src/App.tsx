import { useCallback, useEffect, useState } from "react";
import OnCall from "./OnCall";
import Services from "./Services";
import Team from "./Team";
import type { Desk, Run } from "./types";

const TABS = ["On call and incidents", "Services and readiness", "Team and 1:1s"];

export default function App() {
  const [desk, setDesk] = useState<Desk | null>(null);
  const [tab, setTab] = useState(0);
  const [error, setError] = useState("");
  const [version, setVersion] = useState(0);

  const run: Run = useCallback(async <T,>(path: string, method = "GET", body?: unknown) => {
    setError("");
    try {
      const r = await fetch(path, {
        method, headers: body ? { "content-type": "application/json" } : {}, body: body ? JSON.stringify(body) : undefined,
      });
      const data = await r.json();
      if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : "That input was not accepted");
      if (data.headline) setDesk(data);
      if (data.desk) setDesk(data.desk);
      return data as T;
    } catch (e) {
      setError(e instanceof Error ? e.message : "Request failed");
      return null;
    }
  }, []);

  useEffect(() => { void run("/api/desk"); }, [run]);

  return (
    <main>
      <header>
        <div>
          <h1>DevOps manager desk</h1>
          <p>Who is carrying on-call, which fixes are late, what is not safe to run in production, and what to talk about in each 1:1.</p>
        </div>
        <button className="quiet" onClick={async () => { await run("/api/reset", "POST"); setVersion((v) => v + 1); }}>Reset data</button>
      </header>
      {error && <p role="alert">{error}</p>}
      {!desk ? <p>Loading…</p> : (
        <>
          <section className="totals">
            {desk.headline.map((h) => (
              <div key={h.label}><span>{h.label}</span><strong>{h.value}</strong><small>{h.note}</small></div>
            ))}
          </section>
          <nav>
            {TABS.map((t, i) => (
              <button key={t} className={i === tab ? "" : "quiet"} aria-pressed={i === tab} onClick={() => setTab(i)}>{t}</button>
            ))}
          </nav>
          <div key={version}>
            {tab === 0 && <OnCall desk={desk} run={run} />}
            {tab === 1 && <Services desk={desk} run={run} />}
            {tab === 2 && <Team desk={desk} run={run} />}
          </div>
        </>
      )}
      <footer>All people, services, incidents and costs are invented. Visitors share one data set.</footer>
    </main>
  );
}
