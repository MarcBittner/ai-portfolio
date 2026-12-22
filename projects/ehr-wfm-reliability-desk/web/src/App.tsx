import { useCallback, useEffect, useState } from "react";
import { get, post } from "./api";
import { budget, burn, hoursPerMonth, percent } from "./view";

type Service = { id: string; name: string; product: string; target: number; indicator: string; decision: "Page" | "Ticket" | "Healthy"; burn1h: number; burn6h: number; budgetLeft: number; reason: string; incident: number | null };
type Incident = { id: number; title: string; pagedTo: string; ackedBy: string | null; closed: boolean; impact: string; rootCause: string; action: string; owner: string; due: string; events: { at: string; text: string }[] };
type Order = { id: number; resident: string; community: string; medication: string; dose: string; due: string };
type Recovery = { liveRows: number; liveMatches: boolean; checkpointRows: number; restoredMs: number | null; restoredRows: number | null; matches: boolean | null; swapped: boolean; rtoMinutes: number; orders: Order[] };
type Task = { id: number; name: string; team: string; per_month: number; minutes: number; runbook: boolean; alert: boolean; access: boolean; owner: string };

const tabs = ["Service levels", "On-call and reviews", "Recovery drill", "Ops handover"] as const;
type Tab = (typeof tabs)[number];
type Act = (path: string, body?: unknown) => Promise<any>;

export function App() {
  const [tab, setTab] = useState<Tab>("Service levels");
  const [services, setServices] = useState<Service[]>([]);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [recovery, setRecovery] = useState<Recovery>();
  const [tasks, setTasks] = useState<Task[]>([]);
  const [error, setError] = useState("");
  const [round, setRound] = useState(0);

  const load = useCallback(async () => {
    const [s, i, r, t] = await Promise.all([
      get<Service[]>("/api/services"), get<Incident[]>("/api/incidents"), get<Recovery>("/api/recovery"), get<Task[]>("/api/tasks"),
    ]);
    setServices(s); setIncidents(i); setRecovery(r); setTasks(t);
  }, []);

  useEffect(() => { load().catch((e) => setError(e.message)); }, [load]);

  const act: Act = async (path, body) => {
    setError("");
    try {
      return await post(path, body);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      await load();
    }
  };

  const paging = services.filter((s) => s.decision === "Page");

  return (
    <main>
      <header>
        <div>
          <h1>Senior living platform reliability</h1>
          <p>EHR and workforce software that communities run their shifts on. All data is invented.</p>
        </div>
        <button onClick={async () => { await act("/api/reset"); setTab("Service levels"); setRound(round + 1); }}>Reset sample data</button>
      </header>
      <nav>
        {tabs.map((t) => (
          <button key={t} className={t === tab ? "on" : ""} onClick={() => { setTab(t); setError(""); }}>{t}</button>
        ))}
      </nav>
      {error && <p className="error" role="alert">{error}</p>}

      {tab === "Service levels" && (
        <section>
          <h2>{paging.length ? `${paging.map((s) => s.name).join(", ")} needs a person now` : "Nothing needs a page"}</h2>
          <div className="cards">
            {services.map((s) => (
              <article key={s.id} className={s.decision}>
                <div className="row"><strong>{s.name}</strong><span className="tag">{s.decision}</span></div>
                <small>{s.product} · {s.indicator} · target {percent(s.target, 1)}</small>
                <dl>
                  <div><dt>Burn, 1 hour</dt><dd>{burn(s.burn1h)}</dd></div>
                  <div><dt>Burn, 6 hours</dt><dd>{burn(s.burn6h)}</dd></div>
                  <div><dt>30-day error budget</dt><dd>{budget(s.budgetLeft)}</dd></div>
                </dl>
                <p>{s.reason}.</p>
                {s.incident ? <button onClick={() => setTab("On-call and reviews")}>Open incident</button>
                  : s.decision === "Page" && (
                    <button className="primary" onClick={async () => { await act(`/api/services/${s.id}/page`); setTab("On-call and reviews"); }}>Page on-call</button>
                  )}
              </article>
            ))}
          </div>
        </section>
      )}

      {tab === "On-call and reviews" && (
        <section key={round}>
          {!incidents.length && <p>No incidents. Page on-call from a service that needs it.</p>}
          {incidents.map((i) => <IncidentCard key={i.id} incident={i} act={act} />)}
        </section>
      )}

      {tab === "Recovery drill" && recovery && <RecoveryDrill r={recovery} act={act} />}

      {tab === "Ops handover" && (
        <section>
          <h2>Product teams still spend {hoursPerMonth(tasks)} hours a month on operations work</h2>
          <p>SRE takes a task only when it has a runbook, an alert and production access.</p>
          <table>
            <thead><tr><th>Task</th><th>Product</th><th>Hours a month</th><th>Ready for SRE</th><th>Owner</th></tr></thead>
            <tbody>
              {tasks.map((t) => (
                <tr key={t.id}>
                  <td>{t.name}</td>
                  <td>{t.team}</td>
                  <td>{((t.per_month * t.minutes) / 60).toFixed(1)}</td>
                  <td>
                    {(["runbook", "alert", "access"] as const).map((k) => (
                      <label key={k}><input type="checkbox" checked={t[k]} disabled={t.owner === "SRE"} onChange={() => act(`/api/tasks/${t.id}/check/${k}`)} />{k}</label>
                    ))}
                  </td>
                  <td>{t.owner === "SRE" ? <span className="tag">SRE</span> : <button onClick={() => act(`/api/tasks/${t.id}/hand-over`)}>Move to SRE</button>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
    </main>
  );
}

function IncidentCard({ incident: i, act }: { incident: Incident; act: Act }) {
  const [form, setForm] = useState({ impact: "", rootCause: "", action: "", owner: "", due: "" });
  const [removed, setRemoved] = useState<number>();
  const field = (key: keyof typeof form, label: string, type = "text") => (
    <label>{label}<input type={type} value={form[key]} onChange={(e) => setForm({ ...form, [key]: e.target.value })} /></label>
  );

  return (
    <article className="incident">
      <div className="row"><strong>#{i.id} {i.title}</strong><span className="tag">{i.closed ? "Closed" : i.ackedBy ? "Acknowledged" : "Waiting"}</span></div>
      <ol>{i.events.map((e, n) => <li key={n}><time>{new Date(e.at).toLocaleTimeString()}</time> {e.text}</li>)}</ol>
      {i.closed ? (
        <dl className="review">
          <dt>Resident impact</dt><dd>{i.impact}</dd>
          <dt>Root cause</dt><dd>{i.rootCause}</dd>
          <dt>Action item</dt><dd>{i.action} ({i.owner}, due {i.due})</dd>
          {removed !== undefined && <><dt>PHI check</dt><dd>{removed} items removed before saving</dd></>}
        </dl>
      ) : (
        <>
          <div className="row left">
            <button disabled={!!i.ackedBy} onClick={() => act(`/api/incidents/${i.id}/acknowledge`)}>Acknowledge as {i.pagedTo}</button>
            <button onClick={() => act(`/api/incidents/${i.id}/escalate`)}>Escalate</button>
          </div>
          <h3>Post-incident review</h3>
          <p>Resident names, record numbers, dates and contact details are removed before the review is saved.</p>
          <div className="form">
            {field("impact", "Resident impact")}
            {field("rootCause", "Root cause")}
            {field("action", "Action item")}
            {field("owner", "Action owner")}
            {field("due", "Due date", "date")}
          </div>
          <button className="primary" onClick={async () => { const r = await act(`/api/incidents/${i.id}/review`, form); if (r) setRemoved(r.removed.length); }}>Publish review and close</button>
        </>
      )}
    </article>
  );
}

function RecoveryDrill({ r, act }: { r: Recovery; act: Act }) {
  const damaged = !r.liveMatches;
  return (
    <section>
      <h2>{damaged ? "Medication orders are damaged" : r.swapped ? "Medication orders are back" : "Medication orders are intact"}</h2>
      <div className="row left">
        <button onClick={() => act("/api/recovery/bad-release")} disabled={damaged}>1. Run a bad release</button>
        <button onClick={() => act("/api/recovery/restore")} disabled={!damaged}>2. Restore to just before it</button>
        <button className="primary" onClick={() => act("/api/recovery/swap")} disabled={!damaged || !r.matches}>3. Swap restored orders in</button>
      </div>
      <dl>
        <div><dt>Orders now</dt><dd>{r.liveRows}</dd></div>
        <div><dt>Orders before the release</dt><dd>{r.checkpointRows}</dd></div>
        <div><dt>Restored copy</dt><dd>{r.restoredRows === null ? "none yet" : `${r.restoredRows} orders, ${r.matches ? "checksum matches" : "checksum differs"}`}</dd></div>
        <div><dt>Restore time</dt><dd>{r.restoredMs === null ? "not run" : `${r.restoredMs} ms (objective: ${r.rtoMinutes} min)`}</dd></div>
      </dl>
      <table>
        <thead><tr><th>Due</th><th>Resident</th><th>Community</th><th>Medication</th><th>Dose</th></tr></thead>
        <tbody>
          {r.orders.map((o) => (
            <tr key={o.id} className={o.dose === "0 mg" ? "bad" : ""}><td>{o.due}</td><td>{o.resident}</td><td>{o.community}</td><td>{o.medication}</td><td>{o.dose}</td></tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
