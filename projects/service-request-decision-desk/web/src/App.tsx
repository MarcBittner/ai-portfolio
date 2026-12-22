import { useCallback, useEffect, useState } from "react";
import { call, type Check, type Request } from "./api";
import Detail from "./Detail";
import { clock } from "./view";

export default function App() {
  const [tab, setTab] = useState<"queue" | "check">("queue");
  const [items, setItems] = useState<Request[]>([]);
  const [checks, setChecks] = useState<Check[]>([]);
  const [picked, setPicked] = useState<number | null>(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      setItems(await call<Request[]>("/api/requests"));
      setChecks(await call<Check[]>("/api/rewrite-check"));
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);
  useEffect(() => void load(), [load]);

  const selected = items.find((r) => r.id === picked);
  const open = items.filter((r) => r.status === "open");
  const differ = checks.filter((c) => c.daysLate > 0).length;

  return (
    <main>
      <header>
        <div>
          <h1>Service request decision desk</h1>
          <p>Participant service requests, the team reviews they wait on, and the 3 day decision clock. All data is invented.</p>
        </div>
        <button className="quiet" onClick={async () => { await call("/api/reset", {}); setPicked(null); setError(""); await load(); }}>Reset sample data</button>
      </header>
      <nav>
        <button aria-pressed={tab === "queue"} onClick={() => setTab("queue")}>Request queue</button>
        <button aria-pressed={tab === "check"} onClick={() => setTab("check")}>Rewrite check</button>
      </nav>
      {error && <p className="error" role="alert">{error}</p>}
      {tab === "queue" ? (
        <>
          <section className="stats">
            <div><b>{open.length}</b><span>open requests</span></div>
            <div className="bad"><b>{open.filter((r) => r.daysLeft < 0).length}</b><span>overdue</span></div>
            <div className="warn"><b>{open.filter((r) => r.daysLeft === 0).length}</b><span>due today</span></div>
          </section>
          <div className="columns">
            <section className="card scroll">
              <table>
                <thead><tr><th>Participant and service</th><th>Waiting on</th><th>Clock</th></tr></thead>
                <tbody>
                  {items.map((r) => {
                    const c = clock(r.status, r.daysLeft);
                    return (
                      <tr key={r.id} className={r.id === picked ? "picked" : ""}>
                        <td><button className="link" onClick={() => { setPicked(r.id); setError(""); }}>{r.participant} · {r.service}</button></td>
                        <td>{r.status !== "open" ? r.status : r.missing.join(", ") || "ready to decide"}</td>
                        <td><span className={`tag ${c.tone}`}>{c.text}</span></td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </section>
            {selected
              ? <Detail key={selected.id} r={selected} onChange={load} onError={setError} />
              : <section className="card hint">Choose a request to review it.</section>}
          </div>
        </>
      ) : (
        <section className="card">
          <h2>Old Web Forms page against the new C# rule</h2>
          <p><b>{differ} of {checks.length}</b> past requests got a later due date from the old page. It skipped weekends, but the deadline counts calendar days.</p>
          <div className="scroll">
            <table>
              <thead><tr><th>Request</th><th>Received</th><th>Extended</th><th>Old page said</th><th>Correct due date</th><th>Difference</th></tr></thead>
              <tbody>
                {checks.map((c) => (
                  <tr key={c.id}>
                    <td>#{c.id}</td><td>{c.receivedDay} {c.received}</td><td>{c.extended ? "yes" : "no"}</td><td>{c.legacyDue}</td><td>{c.newDue}</td>
                    <td><span className={`tag ${c.daysLate ? "bad" : "ok"}`}>{c.daysLate ? `${c.daysLate} days late` : "same"}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </main>
  );
}
