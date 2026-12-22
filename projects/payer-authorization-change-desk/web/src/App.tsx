import { useCallback, useEffect, useState } from "react";

type Visit = {
  id: number; visit_date: string; service: string; cpt: string; member_id: string; patient: string;
  auth_number: string | null; status: string | null; units_remaining: number | null; valid_to: string | null;
  state: string;
};
type State = {
  today: string; worklist: Visit[]; revision: string; pending_backfill: number; authorizations: number;
  fingerprint: string; quarantine: { auth_number: string; reason: string }[];
  audit: { at: string; action: string; detail: string }[];
};

async function api<T>(path: string, body?: unknown, method = "GET"): Promise<T> {
  const res = await fetch(path, {
    method,
    headers: body ? { "content-type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail ?? res.statusText);
  return data as T;
}

const SCHEMA: Record<string, string> = {
  "0001": "0001: one column, units_remaining",
  "0002": "0002: old and new columns side by side",
  "0003": "0003: units_approved and units_used only",
};

export function App() {
  const [s, setS] = useState<State>();
  const [visit, setVisit] = useState<Visit>();
  const [note, setNote] = useState("");
  const [onlyBlocked, setOnlyBlocked] = useState(true);

  const refresh = useCallback(() => api<State>("/api/state").then(setS), []);
  useEffect(() => void refresh().catch((e) => setNote(e.message)), [refresh]);

  const act = async (fn: () => Promise<string>) => {
    try {
      setNote(await fn());
      setVisit(undefined);
    } catch (e) {
      setNote((e as Error).message);
    }
    await refresh();
  };
  const loadFile = (adapter: boolean) =>
    act(async () => {
      const c = await api<Record<string, number>>("/api/feed", { adapter }, "POST");
      return `Payer file read: ${c.added} added, ${c.updated} updated, ${c.unchanged} unchanged, ${c.quarantined} held back.`;
    });
  const step = (name: string) =>
    act(async () => (await api<{ message: string }>(`/api/schema/${name}`, undefined, "POST")).message);

  if (!s) return <main>{note || "Loading..."}</main>;
  const blocked = s.worklist.filter((v) => v.state !== "Ready");
  const rows = onlyBlocked ? blocked : s.worklist;

  return (
    <main>
      <header>
        <div>
          <h1>Payer authorization change desk</h1>
          <p>Which upcoming visits lack a usable prior authorization, while the payer and the database both change underneath. All patients are invented.</p>
        </div>
        <button onClick={() => act(async () => (await api("/api/reset", undefined, "POST"), "Sample data reset."))}>Reset sample data</button>
      </header>
      {note && <p className="note" role="status">{note}</p>}

      <div className="cols">
        <section>
          <h2>Visits at risk <span className="count">{blocked.length} of {s.worklist.length}</span></h2>
          <label><input type="checkbox" checked={onlyBlocked} onChange={(e) => setOnlyBlocked(e.target.checked)} /> Show only blocked visits</label>
          <table>
            <thead><tr><th>Visit</th><th>Patient</th><th>Service</th><th>Authorization</th><th>Units left</th><th>State</th></tr></thead>
            <tbody>
              {rows.map((v) => (
                <tr key={v.id}>
                  <td>{v.visit_date.slice(5)}</td>
                  <td><button className="link" onClick={() => api<Visit>(`/api/visits/${v.id}`).then(setVisit).then(refresh)}>{v.patient}</button></td>
                  <td>{v.service}</td>
                  <td>{v.auth_number ?? "none"}</td>
                  <td>{v.units_remaining ?? ""}</td>
                  <td><span className={`tag ${v.state === "Ready" ? "ok" : "bad"}`}>{v.state}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>

        <aside>
          {visit && (
            <section className="detail">
              <h2>{visit.patient}</h2>
              <p>{visit.member_id}. {visit.service} (CPT {visit.cpt}) on {visit.visit_date}. {visit.state}{visit.valid_to ? `, authorization ends ${visit.valid_to}` : ""}.</p>
              <p className="muted">Opening this record was written to the activity log.</p>
            </section>
          )}
          <section>
            <h2>Payer changed its file format</h2>
            <button onClick={() => loadFile(false)}>Load with old reader</button>
            <button className="primary" onClick={() => loadFile(true)}>Load with new adapter</button>
            {s.quarantine.length > 0 && (
              <ul>{s.quarantine.map((q) => <li key={q.auth_number}><b>{q.auth_number}</b> {q.reason}</li>)}</ul>
            )}
          </section>
          <section>
            <h2>Change the schema while in use</h2>
            <p>{SCHEMA[s.revision]}{s.revision === "0002" && `. ${s.pending_backfill} rows to backfill.`}</p>
            <button onClick={() => step("expand")}>1. Expand</button>
            <button onClick={() => step("backfill")}>2. Backfill a batch</button>
            <button onClick={() => step("contract")}>3. Drop old column</button>
            <p className="muted">
              Existing consumers read <a href="/api/v1/authorizations">/api/v1/authorizations</a>: {s.authorizations} rows, fingerprint <code>{s.fingerprint}</code>.
            </p>
          </section>
          <section>
            <h2>Activity log</h2>
            <ul className="log">{s.audit.map((a, i) => <li key={i}><b>{a.action}</b> {a.detail}</li>)}</ul>
          </section>
        </aside>
      </div>
    </main>
  );
}
