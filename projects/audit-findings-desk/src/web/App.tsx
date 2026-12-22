import { useCallback, useEffect, useState } from "react";
import { call, type Engagement, type User } from "./api.js";
import { Assist } from "./Assist.js";
import { FindingView } from "./FindingView.js";
import type { Finding } from "./api.js";

export const words = (s: string) => s.replace(/_/g, " ");

export function App() {
  const [users, setUsers] = useState<User[]>([]);
  const [userId, setUserId] = useState(1);
  const [engagements, setEngagements] = useState<Engagement[]>([]);
  const [engId, setEngId] = useState<number>();
  const [findings, setFindings] = useState<Finding[]>([]);
  const [open, setOpen] = useState<number>();
  const [error, setError] = useState("");
  const [round, setRound] = useState(0);
  const user = users.find((u) => u.id === userId);
  const eng = engagements.find((e) => e.id === engId);

  const fail = useCallback((e: unknown) => setError(e instanceof Error ? e.message : String(e)), []);
  const load = useCallback(async () => {
    const list = await call<Engagement[]>(userId, "/api/engagements");
    setEngagements(list);
    const id = list.some((e) => e.id === engId) ? engId! : list[0]?.id;
    setEngId(id);
    setFindings(id ? await call<Finding[]>(userId, `/api/engagements/${id}/findings`) : []);
  }, [userId, engId]);

  useEffect(() => { call<User[]>(1, "/api/users").then(setUsers, fail); }, [fail]);
  useEffect(() => { load().catch(fail); }, [load, fail, round]);

  return (
    <main>
      <header>
        <div>
          <h1>Audit findings desk</h1>
          <p>Smart contract audit findings, from researcher notes to the client's verified fix.</p>
        </div>
        <label>Signed in as
          <select value={userId} onChange={(e) => { setUserId(Number(e.target.value)); setOpen(undefined); setError(""); }}>
            {users.map((u) => <option key={u.id} value={u.id}>{u.label}</option>)}
          </select>
        </label>
        <button onClick={() => call(userId, "/api/reset", {}).then(() => { setOpen(undefined); setError(""); setRound((n) => n + 1); }, fail)}>Reset sample data</button>
      </header>
      {error && <p className="error" role="alert">{error}</p>}

      <nav>
        {engagements.map((e) => (
          <button key={e.id} aria-pressed={e.id === engId} onClick={() => { setEngId(e.id); setOpen(undefined); }}>
            <strong>{e.client}</strong><span>{e.name}</span>
          </button>
        ))}
      </nav>

      <section>
        <h2>{user?.role === "client" ? "Your published findings" : "Findings"} {eng && <small>Scope: {eng.scope}</small>}</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Severity</th><th>Finding</th><th>Where</th><th>Status</th></tr></thead>
            <tbody>
              {findings.map((f) => (
                <tr key={f.id} className={f.id === open ? "on" : ""}>
                  <td><span className={`sev ${f.severity}`}>{f.severity}</span></td>
                  <td><button className="link" onClick={() => { setOpen(f.id); setError(""); }}>{f.title}</button></td>
                  <td><code>{f.contract} {f.function_name}()</code></td>
                  <td>{words(f.status)}</td>
                </tr>
              ))}
              {!findings.length && <tr><td colSpan={4}>Nothing here yet.</td></tr>}
            </tbody>
          </table>
        </div>
      </section>

      {open && <FindingView key={`${userId}-${open}-${round}`} user={userId} id={open} role={user?.role} changed={() => load().catch(fail)} />}
      {user?.role === "researcher" && engId && (
        <Assist key={`${engId}-${round}`} user={userId} engagement={engId} saved={(id) => { setOpen(id); load().catch(fail); }} />
      )}
    </main>
  );
}
