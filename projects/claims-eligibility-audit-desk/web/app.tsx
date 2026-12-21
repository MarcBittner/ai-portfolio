import { useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

type Row = Record<string, unknown>;
const ROLES = ["care_coordinator", "billing_analyst", "compliance_auditor"] as const;
const SID = Math.random().toString(36).slice(2, 12);

function useApi(role: string) {
  return useCallback(
    async (path: string, body?: unknown): Promise<{ status: number; json: any }> => {
      const r = await fetch(path, {
        method: body === undefined ? "GET" : "POST",
        headers: { "x-session": SID, "x-role": role, "content-type": "application/json" },
        body: body === undefined ? undefined : JSON.stringify(body),
      });
      return { status: r.status, json: await r.json() };
    },
    [role],
  );
}

type Api = ReturnType<typeof useApi>;

function Table({ rows }: { rows: Row[] }) {
  if (!rows.length) return <p className="muted">No rows.</p>;
  const cols = Object.keys(rows[0]);
  return (
    <table>
      <thead><tr>{cols.map((c) => <th key={c}>{c}</th>)}</tr></thead>
      <tbody>{rows.map((r, i) => <tr key={i}>{cols.map((c) => <td key={c}>{String(r[c])}</td>)}</tr>)}</tbody>
    </table>
  );
}

function Claims({ api }: { api: Api }) {
  const [rows, setRows] = useState<Row[]>([]);
  const [q, setQ] = useState("");
  const [msg, setMsg] = useState("");
  const [reason, setReason] = useState("");
  const [open, setOpen] = useState<Record<number, string>>({});
  const load = useCallback(async () => {
    const r = await api("/api/claims?q=" + encodeURIComponent(q));
    setRows(r.json.claims ?? []);
  }, [api, q]);
  useEffect(() => { load(); }, [load]);
  const reveal = async (id: number) => {
    const r = await api("/api/reveal", { claimId: id, reason });
    if (r.status === 200) { setOpen({ ...open, [id]: `${r.json.name}, born ${r.json.dob}` }); setMsg(r.json.alerts.length ? "ALERT raised: " + r.json.alerts[0].rule : "Revealed and logged."); }
    else setMsg(r.json.error);
  };
  return (
    <div>
      <div className="bar"><input placeholder="claim ref or CPT" value={q} onChange={(e) => setQ(e.target.value)} /><input aria-label="reason" placeholder="reason for revealing (10+ characters)" value={reason} onChange={(e) => setReason(e.target.value)} style={{ width: 280 }} /><span className="muted">Patients are masked by default. Revealing needs a reason and is written to the audit trail.</span></div>
      {msg && <p className="warn" data-testid="claims-msg">{msg}</p>}
      <table>
        <thead><tr><th>Claim</th><th>DOS</th><th>CPT</th><th>Paid $</th><th>Eligible on DOS</th><th>Patient</th><th /></tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={String(r.id)}>
              <td>{String(r.claim_ref)}</td><td>{String(r.dos)}</td><td>{String(r.cpt)}</td><td>{String(r.paid)}</td>
              <td className={r.eligible ? "ok" : "bad"}>{r.eligible ? "yes" : "NO"}</td>
              <td>{open[Number(r.id)] ?? `${r.patient} (${r.born})`}</td>
              <td><button className="ghost" onClick={() => reveal(Number(r.id))}>Reveal</button></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Reports({ api }: { api: Api }) {
  const [meta, setMeta] = useState<{ reports: Row[]; proposals: Row[] }>({ reports: [], proposals: [] });
  const [out, setOut] = useState<any>(null);
  const [sql, setSql] = useState("SELECT cpt, COUNT(*) AS n, SUM(paid_cents)/100.0 AS paid FROM v_claims GROUP BY cpt ORDER BY paid DESC");
  const [gate, setGate] = useState<any>(null);
  useEffect(() => { api("/api/reports").then((r) => setMeta(r.json)); }, [api]);
  const runReport = async (id: string) => { setGate(null); setOut((await api("/api/reports/run", { id })).json); };
  const runSql = async (text: string) => {
    setSql(text);
    const r = await api("/api/sql", { sql: text });
    setGate(r.json.gate ?? { ok: false, reasons: [r.json.error] });
    setOut(r.status === 200 ? r.json : null);
  };
  return (
    <div>
      <div className="card">
        {meta.reports.map((r) => (
          <p key={String(r.id)}><button onClick={() => runReport(String(r.id))}>{String(r.title)}</button> <span className="muted">{String(r.why)}</span></p>
        ))}
      </div>
      <div className="card">
        <b>Ad hoc SQL, gated.</b> <span className="muted">Over the minimized views only: v_claims, v_eligibility_min, v_auth_min. These are examples of what a coding agent returns; the gate that judges them is plain code, not a model.</span>
        <div className="steps">
          {meta.proposals.map((p) => <button key={String(p.id)} className="ghost" onClick={() => runSql(String(p.sql))}>Agent proposal: {String(p.title)}</button>)}
        </div>
        <textarea value={sql} onChange={(e) => setSql(e.target.value)} />
        <button onClick={() => runSql(sql)}>Review and run</button>
        {gate && (gate.ok ? <p className="ok" data-testid="gate">Gate passed: single read-only statement on allowed views.</p> : <div className="bad" data-testid="gate">Gate blocked it:<ul>{gate.reasons.map((x: string) => <li key={x}>{x}</li>)}</ul></div>)}
      </div>
      {out && out.rows && (
        <div className="card" data-testid="result">
          {out.sql && <pre>{out.sql}</pre>}
          <p className="muted">{out.rows.length} rows{out.truncated ? " (first 100)" : ""}</p>
          <Table rows={out.rows} />
        </div>
      )}
    </div>
  );
}

function Migration({ api }: { api: Api }) {
  const [st, setSt] = useState<any>(null);
  const [err, setErr] = useState("");
  const refresh = useCallback(async () => setSt((await api("/api/migration")).json), [api]);
  useEffect(() => { refresh(); }, [refresh]);
  const go = async (action: string) => {
    const r = await api("/api/migration/step", { action });
    setErr(r.status === 200 ? "" : r.json.error);
    refresh();
  };
  if (!st) return null;
  const phases = ["start", "expanded", "backfilled", "cutover", "contracted"];
  return (
    <div>
      <p className="muted">Plan names live as free text on each member. The change moves them to a plans table without a maintenance window: expand, backfill in batches, review the leftovers, cut readers over, keep a rollback until you contract.</p>
      <div className="steps">{phases.map((p) => <span key={p} className={"pill" + (p === st.phase ? " on" : "")}>{p}</span>)}</div>
      <div className="card">
        Members with a plan_id: <b>{st.backfilled}</b> of {st.members}. Without one and unmatched: <b className={st.unmatched ? "bad" : "ok"}>{st.unmatched}</b> text values. Readers use: <b>{st.readsFrom}</b>
        <div className="steps">
          {["expand", "backfill", "resolve", "cutover", "rollback", "contract"].map((a) => <button key={a} disabled={!st.canDo.includes(a)} onClick={() => go(a)} className={a === "rollback" ? "ghost" : ""}>{a}</button>)}
          <button className="ghost" onClick={() => go("cutover")}>try cutover now</button>
        </div>
        {err && <p className="bad" data-testid="mig-err">{err}</p>}
        {st.unmatchedList?.length > 0 && <Table rows={st.unmatchedList} />}
      </div>
      <pre data-testid="mig-log">{st.log.join("\n") || "No steps yet."}</pre>
    </div>
  );
}

function Audit({ api }: { api: Api }) {
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState("");
  const [tamper, setTamper] = useState("");
  const load = useCallback(async () => {
    const r = await api("/api/audit");
    if (r.status === 200) { setD(r.json); setErr(""); } else { setD(null); setErr(r.json.error + " Switch the role to compliance_auditor."); }
  }, [api]);
  useEffect(() => { load(); }, [load]);
  if (err) return <p className="bad">{err}</p>;
  if (!d) return null;
  return (
    <div>
      <p>Chain of {d.total} entries: <b className={d.chain.ok ? "ok" : "bad"} data-testid="chain">{d.chain.ok ? "intact" : "BROKEN at " + d.chain.brokenAt}</b>{" "}
        <button className="ghost" onClick={async () => { setTamper((await api("/api/audit/tamper", {})).json.message ?? "edit allowed"); load(); }}>Try to edit row 1</button> <span data-testid="tamper">{tamper}</span></p>
      {d.alerts.map((a: any) => (
        <div key={a.id} className="card alert" data-testid="alert"><b>{a.rule}</b>: {a.actor} at {a.at}<ol>{a.runbook.map((s: string) => <li key={s}>{s}</li>)}</ol></div>
      ))}
      <Table rows={d.rows.map((r: Row) => ({ seq: r.seq, ts: r.ts, actor: r.actor, role: r.role, action: r.action, target: r.target, detail: r.detail }))} />
    </div>
  );
}

function App() {
  const [role, setRole] = useState<string>("billing_analyst");
  const [tab, setTab] = useState("claims");
  const api = useApi(role);
  const tabs: [string, string][] = [["claims", "Claims and PHI"], ["reports", "SQL reporting"], ["migration", "Safe migration"], ["audit", "Audit and alerts"]];
  return (
    <>
      <header>
        <h1>Claims and eligibility desk</h1>
        <p>Find the claims that will bounce, check the numbers that look wrong, change the schema without downtime, and see who looked at which patient. Seeded with 120 fictional members.</p>
      </header>
      <main>
        <div className="card guide">
          <b>Try this in three minutes</b>
          <ol>
            <li>Claims: a patient shows as "M*** A." Press Reveal three times with a reason. The third raises an alert.</li>
            <li>SQL reporting: run "Claims with no eligibility", then press the agent proposal that deletes rows. The gate stops it and says why.</li>
            <li>Safe migration: press "try cutover now" first, it is refused. Then expand, backfill three times, resolve, cutover; roll back and forward again.</li>
            <li>Audit: switch the role to compliance_auditor, read the trail and the alert runbook, and try to edit row 1.</li>
          </ol>
        </div>
        <div className="bar">
          <label htmlFor="role">Acting as</label>
          <select id="role" value={role} onChange={(e) => setRole(e.target.value)}>{ROLES.map((r) => <option key={r}>{r}</option>)}</select>
          <button className="ghost" onClick={async () => { await api("/api/reset", {}); location.reload(); }}>Reset data</button>
        </div>
        <nav>{tabs.map(([k, l]) => <button key={k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>{l}</button>)}</nav>
        {tab === "claims" && <Claims api={api} />}
        {tab === "reports" && <Reports api={api} />}
        {tab === "migration" && <Migration api={api} />}
        {tab === "audit" && <Audit api={api} />}
      </main>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
