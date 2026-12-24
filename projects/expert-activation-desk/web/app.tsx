import { useCallback, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";

type Project = { id: number; name: string; field: string; seats: number; due: string; days_left: number; active: number; in_progress: number };
type Expert = {
  id: number; project_id: number; name: string; legal_name: string; id_document_name: string; country: string; score: number;
  rubric: { label: string; score: number }[]; step: string; state: string; problem: string | null; version: number; hours_in_step: number;
};
type Board = { projects: Project[]; experts: Expert[]; payments_up: boolean };
type History = { events: { at: string; actor: string; message: string }[]; records: { step: string; reference: string; requests: number }[] };

const STEP: Record<string, string> = { review: "Interview review", identity: "Identity check", contract: "Contract", payout: "Payout account", access: "Project access", active: "Working" };
const STATE: Record<string, string> = { failed: "Failed", review: "Needs review", waiting: "Waiting on expert", queued: "Running", active: "Active", rejected: "Rejected" };
const FILTERS = [["stuck", "Stuck"], ["all", "All experts"]] as const;

async function api<T>(path: string, body?: object): Promise<T> {
  const r = await fetch(path, body ? { method: "POST", body: JSON.stringify(body) } : undefined);
  const data = await r.json().catch(() => ({ error: "The server did not answer. Try again." }));
  if (!r.ok) throw new Error(data.error);
  return data;
}

function App() {
  const [board, setBoard] = useState<Board>();
  const [picked, setPicked] = useState<number>();
  const [history, setHistory] = useState<History>();
  const [filter, setFilter] = useState<string>("stuck");
  const [msg, setMsg] = useState<{ ok: boolean; text: string }>();
  const [name, setName] = useState("");
  const [note, setNote] = useState("");
  const detail = useRef<HTMLDivElement>(null);

  const load = useCallback(async () => {
    setBoard(await api<Board>("/api/board"));
    if (picked) setHistory(await api<History>(`/api/experts/${picked}`));
  }, [picked]);

  useEffect(() => {
    load().catch((e) => setMsg({ ok: false, text: e.message }));
    const t = setInterval(() => load().catch(() => {}), 1500);
    return () => clearInterval(t);
  }, [load]);

  useEffect(() => {
    detail.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [picked]);

  async function run(path: string, body: object, done: string) {
    try {
      await api(path, body);
      setMsg({ ok: true, text: done });
    } catch (e) {
      setMsg({ ok: false, text: (e as Error).message });
    }
    await load();
  }

  if (!board) return <p>{msg?.text ?? "Loading…"}</p>;
  const sel = board.experts.find((e) => e.id === picked);
  const stuck = board.experts.filter((e) => ["failed", "review", "waiting"].includes(e.state));
  const rows = filter === "stuck" ? stuck : board.experts;
  const project = (id: number) => board.projects.find((p) => p.id === id)!;
  const payoutFailed = board.experts.filter((e) => e.state === "failed" && e.step === "payout").length;

  function open(e: Expert) {
    setPicked(e.id);
    setHistory(undefined);
    setName(e.legal_name);
    setNote("");
    setMsg(undefined);
  }
  const act = (action: string, done: string, extra: object = {}) => run(`/api/experts/${sel!.id}/${action}`, { version: sel!.version, ...extra }, done);

  return (
    <>
      <div className="cards">
        {board.projects.map((p) => (
          <div className="card" key={p.id}>
            <b>{p.name}</b>
            <div className="dim">Starts in {p.days_left} days ({p.due})</div>
            <div className="bar"><i style={{ width: `${Math.min(100, (p.active / p.seats) * 100)}%` }} /></div>
            <div>{p.active} of {p.seats} experts working · {p.in_progress} in the pipeline</div>
          </div>
        ))}
      </div>

      <div className="card row">
        <b>Payments service:</b>
        <span className={`pill ${board.payments_up ? "active" : "failed"}`}>{board.payments_up ? "Up" : "Down"}</span>
        <button className="alt" onClick={() => run("/api/payments", { up: !board.payments_up }, board.payments_up ? "Payments service is now down (simulated)." : "Payments service is back up (simulated).")}>
          {board.payments_up ? "Simulate outage" : "Restore service"}
        </button>
        <button disabled={!payoutFailed} onClick={() => run("/api/retry-step", { step: "payout" }, "Queued every failed payout account again.")}>
          Retry all failed payouts ({payoutFailed})
        </button>
        <button className="alt" onClick={() => { setPicked(undefined); run("/api/reset", {}, "Sample data restored."); }}>Reset sample data</button>
      </div>

      {msg && <div className={`msg ${msg.ok ? "ok" : "err"}`} role="status">{msg.text}</div>}

      <div className="row">
        {FILTERS.map(([key, label]) => (
          <button key={key} className={filter === key ? "" : "alt"} onClick={() => setFilter(key)}>
            {label} ({key === "stuck" ? stuck.length : board.experts.length})
          </button>
        ))}
      </div>

      <div className="card scroll" style={{ marginTop: 8 }}>
        <table>
          <thead><tr><th>Expert</th><th>Project</th><th>Step</th><th>State</th><th>What is wrong</th><th>In step</th><th></th></tr></thead>
          <tbody>
            {rows.map((e) => (
              <tr key={e.id} className={e.id === picked ? "sel" : ""}>
                <td><b>{e.name}</b><div className="dim">{e.country} · score {e.score}</div></td>
                <td>{project(e.project_id).name}</td>
                <td>{STEP[e.step]}</td>
                <td><span className={`pill ${e.state}`}>{STATE[e.state]}</span></td>
                <td>{e.problem ?? (e.state === "review" ? "Score is under 75, a person must decide" : "")}</td>
                <td>{e.hours_in_step} h</td>
                <td><button className="alt" onClick={() => open(e)}>Open</button></td>
              </tr>
            ))}
            {!rows.length && <tr><td colSpan={7}>Nobody is stuck.</td></tr>}
          </tbody>
        </table>
      </div>

      {sel && (
        <div className="card" ref={detail} style={{ marginTop: 12 }}>
          <h2 style={{ marginTop: 0 }}>{sel.name} · {STEP[sel.step]} · <span className={`pill ${sel.state}`}>{STATE[sel.state]}</span></h2>
          {sel.problem && <div>{sel.problem}</div>}

          {sel.state === "failed" && sel.step === "identity" && (
            <>
              <div className="dim">ID document reads: <b>{sel.id_document_name}</b></div>
              <label htmlFor="legal">Legal name</label>
              <input id="legal" value={name} onChange={(e) => setName(e.target.value)} />
              <p><button onClick={() => act("fix-name", "Name corrected, identity check queued.", { legalName: name })}>Save name and retry</button></p>
            </>
          )}
          {sel.state === "failed" && sel.step !== "identity" && (
            <p><button onClick={() => act("retry", "Queued again.")}>Retry this step</button></p>
          )}
          {sel.state === "waiting" && (
            <p className="row">
              <button onClick={() => act("remind", "Reminder recorded.")}>Send reminder</button>
              <button className="alt" onClick={() => act("sign", "Signature received.")}>Simulate signature</button>
            </p>
          )}
          {sel.state === "review" && (
            <>
              <ul>{sel.rubric.map((r) => <li key={r.label}>{r.label}: {r.score}</li>)}</ul>
              <label htmlFor="note">Reason for your decision</label>
              <textarea id="note" rows={2} value={note} onChange={(e) => setNote(e.target.value)} />
              <p className="row">
                <button onClick={() => act("review", "Approved. Activation has started.", { decision: "approve", note })}>Approve</button>
                <button className="alt" onClick={() => act("review", "Rejected.", { decision: "reject", note })}>Reject</button>
              </p>
            </>
          )}

          <h2>Vendor records</h2>
          {history?.records.length ? (
            <ul>{history.records.map((r) => <li key={r.reference}>{STEP[r.step]}: {r.reference}, requested {r.requests} {r.requests === 1 ? "time" : "times"}</li>)}</ul>
          ) : <div className="dim">None yet.</div>}
          <h2>History</h2>
          <ul>{history?.events.map((e, i) => <li key={i}><span className="dim">{new Date(e.at).toLocaleString()} · {e.actor}</span> {e.message}</li>)}</ul>
        </div>
      )}
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
