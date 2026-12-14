import { useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

type Login = { firm: string; user: string; role: string; token: string };
type Intake = {
  id: number; status: string; engine: string; text: string; matterId: string | null; createdBy: string;
  extracted: { client: string | null; adverse: string | null; matterType: string | null; incidentDate: string | null };
  conflicts: { kind: string; party: string; matterId: string }[];
  deadline: { date: string; basis: string; daysLeft: number } | null;
  draft: string;
};
type Matter = { id: string; title: string; type: string; adverse: string; status: string; deadline: string | null; client: string };
type Audit = { user: string; action: string; detail: string; at: string };

const SAMPLES: [string, string][] = [
  ["Clean slip-and-fall", "Hello, my name is Rosa Delgado. I slipped on a wet lobby floor with no warning sign on 2026-11-20 and broke my wrist. I want to sue Pinecrest Mall Operators. Please call me."],
  ["Suing an existing client", "My name is Alan Brooks. I am suing Northgate Dental Group for a breach of our supplier agreement. They stopped paying invoices on 2026-03-02."],
  ["Deadline is days away", "My name is Jordan Pike. I was fired the day after I reported unpaid wages by my employer, Lumen Freight Inc. on December 20, 2025. I want to file against Lumen Freight Inc."],
];

async function api<T>(token: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, { method: body === undefined ? "GET" : "POST", headers: { authorization: `Bearer ${token}`, "content-type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) });
  const j = await res.json();
  if (!res.ok) throw new Error(j.error ?? `HTTP ${res.status}`);
  return j as T;
}

function App() {
  const [logins, setLogins] = useState<Login[]>([]);
  const [token, setToken] = useState("");
  const [text, setText] = useState(SAMPLES[0][1]);
  const [intakes, setIntakes] = useState<Intake[]>([]);
  const [matters, setMatters] = useState<Matter[]>([]);
  const [audit, setAudit] = useState<Audit[]>([]);
  const [override, setOverride] = useState<Record<number, string>>({});
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    fetch("/api/firms").then((r) => r.json()).then((l: Login[]) => { setLogins(l); setToken(l[0].token); });
  }, []);

  const reload = useCallback(async () => {
    if (!token) return;
    const [i, m, a] = await Promise.all([api<Intake[]>(token, "/api/intakes"), api<Matter[]>(token, "/api/matters"), api<Audit[]>(token, "/api/audit")]);
    setIntakes(i); setMatters(m); setAudit(a);
  }, [token]);
  useEffect(() => { setMsg(""); reload().catch((e) => setMsg(String(e.message))); }, [reload]);

  const run = async (f: () => Promise<unknown>) => {
    setBusy(true); setMsg("");
    try { await f(); await reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  const me = logins.find((l) => l.token === token);

  return (
    <>
      <header>
        <h1>Intake and matter workspace for law firms</h1>
        <p>A prospective client's message becomes a conflict-checked, deadline-aware engagement draft. A partner approves it. Every firm sees only its own data. All data is made up.</p>
      </header>
      <main>
        <div>
          <section>
            <h2>1. Sign in as</h2>
            <select aria-label="user" value={token} onChange={(e) => setToken(e.target.value)}>
              {logins.map((l) => <option key={l.token} value={l.token}>{l.firm}: {l.user} ({l.role})</option>)}
            </select>
            <p className="mut">Switch to the other firm and send the same message: the conflict result changes because each firm's clients are invisible to the other.</p>
          </section>
          <section>
            <h2>2. Paste an intake message</h2>
            <div className="row">{SAMPLES.map(([n, t]) => <button key={n} className="alt" onClick={() => setText(t)}>{n}</button>)}</div>
            <textarea aria-label="message" value={text} onChange={(e) => setText(e.target.value)} />
            <div className="row"><button disabled={busy || !token} onClick={() => run(() => api(token, "/api/intakes", { text }))}>Analyze intake</button></div>
            {msg && <p className="bad" role="alert">{msg}</p>}
          </section>
          <section>
            <h2>Open matters at {me?.firm}</h2>
            <table><thead><tr><th>ID</th><th>Client</th><th>Adverse</th><th>File by</th></tr></thead>
              <tbody>{matters.map((m) => <tr key={m.id}><td>{m.id}</td><td>{m.client}</td><td>{m.adverse}</td><td>{m.deadline ?? ""}</td></tr>)}</tbody></table>
          </section>
        </div>
        <div>
          <section>
            <h2>3. Review and decide</h2>
            {intakes.length === 0 && <p className="mut">No intakes yet. Press Analyze intake.</p>}
            {intakes.map((i) => (
              <div key={i.id} style={{ borderTop: "1px solid var(--line)", paddingTop: 8, marginTop: 8 }}>
                <div><b>Intake {i.id}</b> <span className="tag">{i.status}{i.matterId ? ` → ${i.matterId}` : ""}</span> <span className="mut">read by: {i.engine}</span></div>
                <div>Client: <b>{i.extracted.client ?? "?"}</b> · Adverse: <b>{i.extracted.adverse ?? "?"}</b> · {i.extracted.matterType ?? "type?"} · incident {i.extracted.incidentDate ?? "?"}</div>
                {i.deadline && <div className={i.deadline.daysLeft < 30 ? "bad" : "warn"}>File by {i.deadline.date}, {i.deadline.daysLeft} days left ({i.deadline.basis})</div>}
                {i.conflicts.map((c, k) => <div key={k} className="bad">Conflict: {c.kind.replace(/-/g, " ")}: {c.party} ({c.matterId})</div>)}
                {i.conflicts.length === 0 && <div className="ok">No conflict among this firm's clients and adverse parties.</div>}
                <pre>{i.draft}</pre>
                {i.status === "draft" && (
                  <div className="row">
                    {i.conflicts.length > 0 && <input type="text" placeholder="Written reason to proceed despite the conflict (10+ characters)" value={override[i.id] ?? ""} onChange={(e) => setOverride({ ...override, [i.id]: e.target.value })} />}
                    <button disabled={busy} onClick={() => run(() => api(token, `/api/intakes/${i.id}/approve`, { override: override[i.id] ?? "" }))}>Approve as {me?.role ?? "user"}</button>
                  </div>
                )}
              </div>
            ))}
          </section>
          <section>
            <h2>Audit trail</h2>
            <table><tbody>{audit.map((a, k) => <tr key={k}><td>{a.at.slice(11, 19)}</td><td>{a.user}</td><td>{a.action}</td><td>{a.detail}</td></tr>)}</tbody></table>
          </section>
        </div>
      </main>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
