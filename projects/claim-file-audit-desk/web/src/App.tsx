import { useEffect, useState } from "react";
import { call } from "./api";
import { Ask } from "./Ask";
import { Detail } from "./Detail";
import type { Board } from "./types";
import { Filter, filterFiles, pct, timer } from "./view";

export function App() {
  const [board, setBoard] = useState<Board>();
  const [selected, setSelected] = useState<number>();
  const [filter, setFilter] = useState<Filter>("all");
  const [preread, setPreread] = useState("");
  const [error, setError] = useState("");
  const [round, setRound] = useState(0);

  const load = () => call<Board>("/api/board").then(setBoard).catch((e) => setError(e.message));
  useEffect(() => { load(); }, []);

  if (!board) return <main><p>{error || "Loading claim files..."}</p></main>;
  const [dept, ...rest] = board.scorecards;

  return (
    <main>
      <header>
        <div>
          <h1>Claim file desk</h1>
          <p>Where every property claim stands, from signing to settlement. Invented firm, clients and figures.</p>
        </div>
        <button onClick={async () => { await call("/api/reset", {}); setSelected(undefined); setPreread(""); setRound(round + 1); load(); }}>Reset sample data</button>
      </header>
      {error && <p role="alert">{error}</p>}

      <section className="kpis">
        <Kpi label="45-day audit score" value={pct(dept.audit_45_pct)} note="target 90%" />
        <Kpi label="Submitted within 30 days" value={pct(dept.submitted_30_pct)} note={`average day ${dept.avg_days_to_submit}`} />
        <Kpi label="Files past a stage timer" value={String(dept.past_timer)} note={`of ${dept.open_files} open`} />
        <Kpi label="Collected of submitted" value={pct(dept.collected_pct)} note={`$${Math.round(dept.collected / 1000)}k of $${Math.round(dept.claimed / 1000)}k`} />
      </section>

      <section>
        <h2>Claim files</h2>
        <div className="row">
          {(["all", "late", "failing"] as Filter[]).map((f) => (
            <button key={f} aria-pressed={filter === f} onClick={() => setFilter(f)}>
              {f === "all" ? "All files" : f === "late" ? "Past timer" : "Failing a check"}
            </button>
          ))}
        </div>
        <div className="scroll">
          <table>
            <thead><tr><th>File</th><th>Timer</th><th>Stage</th><th>Adjuster</th><th>Peril</th><th>Days signed</th><th>Checks passed</th></tr></thead>
            <tbody>
              {filterFiles(board.files, filter).map((f) => (
                <tr key={f.id} className={f.id === selected ? "open" : ""}>
                  <td><button className="link" onClick={() => setSelected(f.id)}>{f.insured}</button> <small className="ref">{f.ref}</small></td>
                  <td className={f.overdue ? "bad" : ""}>{timer(f)}</td>
                  <td>{f.stage_name}</td><td>{f.adjuster}</td><td>{f.peril}</td>
                  <td>{f.age_days}</td>
                  <td className={f.passed < f.total ? "bad" : "good"}>{f.passed} of {f.total}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {selected !== undefined && <Detail key={`${selected}-${round}`} id={selected} onChange={load} />}

      <Ask key={`ask-${selected}-${round}`} file={board.files.find((f) => f.id === selected)} />

      <section>
        <h2>Scorecards by pod and adjuster</h2>
        <p><a href="/api/scorecards.csv">Download CSV for Excel or Power BI</a></p>
        <div className="scroll">
          <table>
            <thead><tr><th>Name</th><th>Tier</th><th>Open files</th><th>Past timer</th><th>45-day audit</th><th>In 30 days</th><th>Collected</th></tr></thead>
            <tbody>
              {rest.map((s) => (
                <tr key={s.level + s.name} className={s.level === "Pod" ? "pod" : ""}>
                  <td>{s.name}</td><td>{s.level === "Pod" ? "" : s.tier}</td><td>{s.open_files}</td><td>{s.past_timer}</td>
                  <td>{pct(s.audit_45_pct)}</td><td>{pct(s.submitted_30_pct)}</td><td>{pct(s.collected_pct)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h2>Findings: system fixes and coaching</h2>
        {board.backlog.length === 0 ? <p>Nothing raised yet. Open a file with a failed check.</p> : (
          <div className="scroll">
            <table>
              <thead><tr><th>Goes to</th><th>Check</th><th>Files</th></tr></thead>
              <tbody>
                {board.backlog.map((b) => (
                  <tr key={b.outcome + b.check_key}><td>{b.outcome === "system fix" ? "Platform backlog" : "Coaching"}</td><td>{b.check_key}</td><td>{b.files}: {b.refs}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <button onClick={() => call<{ text: string }>("/api/preread").then((r) => setPreread(r.text))}>Write weekly pre-read</button>
        {preread && <pre>{preread}</pre>}
      </section>
      <footer>Stage gates, timers and scores are computed in PostgreSQL and Python. The model only words answers from the written standards.</footer>
    </main>
  );
}

function Kpi({ label, value, note }: { label: string; value: string; note: string }) {
  return <div className="kpi"><span>{label}</span><strong>{value}</strong><small>{note}</small></div>;
}
