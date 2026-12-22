import { useCallback, useEffect, useState } from "react";

type Load = {
  id: string; carrier: string; dispatcher: string; origin: string; destination: string; cargo: string;
  appointment: string; last_city: string; last_seen: string; eta: string | null; status: string;
  call_id: number | null; replies: { label: string; text: string }[];
};
type Call = {
  id: number; load_id: string; phase: "reply" | "review" | "failed" | "done";
  waiting: { question?: string; why?: string; can_approve?: boolean } | null;
  trace: { step: string; ok: boolean; detail: string; ms: number }[];
  checks: { name: string; ok: boolean; detail: string }[];
  failed_step: string; city: string; eta: string; outcome: string; sent: number;
};

const when = (s: string) =>
  new Date(s).toLocaleString("en-US", { weekday: "short", hour: "numeric", minute: "2-digit" });

async function api<T>(path: string, body?: unknown): Promise<T> {
  const r = await fetch(path, body === undefined ? undefined : {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error((await r.json().catch(() => null))?.detail ?? `Request failed (${r.status})`);
  return r.json();
}

export function App() {
  const [data, setData] = useState<{ now: string; loads: Load[] } | null>(null);
  const [picked, setPicked] = useState("LD-4821");
  const [call, setCall] = useState<Call | null>(null);
  const [text, setText] = useState("");
  const [down, setDown] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const load = data?.loads.find((l) => l.id === picked);

  const refresh = useCallback(() => api<{ now: string; loads: Load[] }>("/api/loads").then(setData), []);
  useEffect(() => { refresh().catch((e) => setError(e.message)); }, [refresh]);
  const callId = load?.call_id;
  useEffect(() => {
    setCall(null);
    if (callId) api<Call>(`/api/calls/${callId}`).then(setCall).catch((e) => setError(e.message));
  }, [picked, callId]);

  async function run(job: () => Promise<Call | null>) {
    setBusy(true);
    setError("");
    try {
      setCall(await job());
      setText("");
    } catch (e) {
      setError((e as Error).message);
    }
    await refresh().catch(() => {});
    setBusy(false);
  }

  if (!data || !load) return <main><p>{error || "Loading loads..."}</p></main>;
  return (
    <main>
      <header>
        <h1>Carrier check call agent</h1>
        <p>
          These loads have gone quiet. The agent calls the carrier, reads the answer, checks it can be true, updates
          the load and tells the shipper. You play the carrier's dispatcher. Sample data, clock set to {when(data.now)}.
        </p>
        <button className="ghost" disabled={busy} onClick={() => run(async () => { await api("/api/reset", {}); return null; })}>
          Reset sample data
        </button>
      </header>

      <section className="card scroll">
        <table>
          <thead>
            <tr><th>Load</th><th>Lane</th><th>Carrier</th><th>Appointment</th><th>Last seen</th><th>ETA</th><th>Status</th></tr>
          </thead>
          <tbody>
            {data.loads.map((l) => (
              <tr key={l.id} className={l.id === picked ? "on" : ""}>
                <td><button className="link" onClick={() => { setPicked(l.id); setError(""); }}>{l.id}</button></td>
                <td>{l.origin} to {l.destination}<small>{l.cargo}</small></td>
                <td>{l.carrier}</td>
                <td>{when(l.appointment)}</td>
                <td>{l.last_city}<small>{when(l.last_seen)}</small></td>
                <td>{l.eta ? when(l.eta) : "unknown"}</td>
                <td><span className={`tag ${l.status === "On time" ? "good" : l.status === "Running late" ? "bad" : "warn"}`}>{l.status}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <div className="cols">
        <section className="card">
          <h2>Call about {load.id}</h2>
          <div className="row">
            <button disabled={busy} onClick={() => run(() => api<Call>(`/api/loads/${load.id}/call`, { shipper_down: down }))}>
              Call carrier
            </button>
            <label><input type="checkbox" checked={down} onChange={(e) => setDown(e.target.checked)} /> Shipper system is down</label>
          </div>
          {error && <p className="bad" role="alert">{error}</p>}
          {busy && <p>Working...</p>}

          {call?.phase === "reply" && (
            <>
              <p className="said"><b>Agent:</b> {call.waiting?.question}</p>
              <p>Answer as {load.dispatcher}. Pick a reply or type your own.</p>
              <div className="row">
                {load.replies.map((r) => (
                  <button key={r.label} className="ghost" onClick={() => setText(r.text)}>{r.label}</button>
                ))}
              </div>
              <textarea aria-label="Carrier reply" rows={3} maxLength={400} value={text} onChange={(e) => setText(e.target.value)} />
              <button disabled={busy || !text.trim()} onClick={() => run(() => api<Call>(`/api/calls/${call.id}/reply`, { text }))}>
                Send reply
              </button>
            </>
          )}

          {call?.phase === "review" && (
            <div className="hold">
              <h3>Held for a person</h3>
              <p>{call.waiting?.why}</p>
              <div className="row">
                <button disabled={busy || !call.waiting?.can_approve} onClick={() => run(() => api<Call>(`/api/calls/${call.id}/review`, { approve: true }))}>
                  Approve update
                </button>
                <button className="ghost" disabled={busy} onClick={() => run(() => api<Call>(`/api/calls/${call.id}/review`, { approve: false }))}>
                  Close without change
                </button>
              </div>
            </div>
          )}

          {call?.phase === "failed" && (
            <div className="hold">
              <h3>Failed at {call.failed_step}</h3>
              <p>The load is saved. The shipper has not been told. Retry runs only the failed step, so the carrier is not called again.</p>
              <button disabled={busy} onClick={() => run(() => api<Call>(`/api/calls/${call.id}/retry`, {}))}>Retry failed step</button>
            </div>
          )}

          {call?.phase === "done" && <p className="said">{call.outcome}</p>}

          {!!call?.checks.length && (
            <ul className="checks">
              {call.checks.map((c) => (
                <li key={c.name}><span className={`tag ${c.ok ? "good" : "bad"}`}>{c.ok ? "Pass" : "Fail"}</span> <b>{c.name}.</b> {c.detail}</li>
              ))}
            </ul>
          )}
        </section>

        <section className="card">
          <h2>Run trace</h2>
          {!call?.trace.length && <p>Each step the agent takes appears here.</p>}
          <ol>
            {call?.trace.map((t, i) => (
              <li key={i}>
                <code>{t.step}</code> <span className={`tag ${t.ok ? "good" : "bad"}`}>{t.ok ? "ok" : "stopped"}</span> <small>{t.ms} ms</small>
                <div>{t.detail}</div>
              </li>
            ))}
          </ol>
          {call && <p>Shipper updates sent for this call: <b>{call.sent}</b></p>}
        </section>
      </div>
    </main>
  );
}
